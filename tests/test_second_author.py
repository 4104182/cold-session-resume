#!/usr/bin/env python3
"""Offline regression tests for coldsess transcript cleanup and session resume.

Written by a model of another vendor than the one that wrote the code, so both do not share one blind spot.
Uses unittest and the Python 3.9 standard library.
"""

import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


def claude_message(role, content):
    return {"type": role, "message": {"content": content}}


class ColdsessTests(unittest.TestCase):
    def setUp(self):
        source = Path(__file__).resolve().parents[1] / "coldsess.py"
        self.assertTrue(source.is_file(), "Missing source file: %s" % source)

        sandbox = contextlib.ExitStack()
        self.addCleanup(sandbox.close)
        base = Path(sandbox.enter_context(tempfile.TemporaryDirectory())).resolve()
        fake_home = base / "user"
        self.home = base / "coldsess"
        self.transcripts = base / "transcripts"
        for folder in (fake_home, self.home, self.transcripts):
            folder.mkdir()

        sandbox.enter_context(mock.patch.dict(os.environ, {
            "HOME": str(fake_home),
            "USERPROFILE": str(fake_home),
            "COLDSESS_HOME": str(self.home),
            "COLDSESS_ROOTS": str(self.transcripts),
            "COLDSESS_LLM_CMD": "",
            "COLDSESS_EMBED_CMD": "",
        }))
        sandbox.enter_context(mock.patch.object(Path, "home", return_value=fake_home))
        sandbox.enter_context(mock.patch.object(
            subprocess, "Popen", side_effect=AssertionError("Unexpected process launch")
        ))
        self.run_process = sandbox.enter_context(mock.patch.object(
            subprocess, "run", side_effect=AssertionError("Unexpected command")
        ))
        for name in ("socket", "getaddrinfo", "gethostbyname", "gethostbyname_ex"):
            sandbox.enter_context(mock.patch.object(
                socket, name, side_effect=AssertionError("Unexpected network access")
            ))

        spec = importlib.util.spec_from_file_location("coldsess", source)
        self.coldsess = importlib.util.module_from_spec(spec)
        with mock.patch.object(sys, "dont_write_bytecode", True):
            spec.loader.exec_module(self.coldsess)

    def transcript(self, name, *rows, tail=""):
        path = self.transcripts / (name + ".jsonl")
        text = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        path.write_text(text + tail, encoding="utf-8")
        os.utime(path, (946684800, 946684800))
        return path

    def cli(self, *args):
        stdout, stderr = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            status = self.coldsess.main(list(args))
        return status, stdout.getvalue(), stderr.getvalue()

    def model_reply(self, stdout, returncode=0, stderr=b""):
        os.environ["COLDSESS_LLM_CMD"] = "fake-coldsess-model"
        self.run_process.reset_mock()
        self.run_process.side_effect = None
        self.run_process.return_value = subprocess.CompletedProcess(
            ["fake-coldsess-model"], returncode, stdout, stderr
        )

    def test_plain_brief_masks_secrets_and_ignores_broken_records(self):
        """Catch secret leaks, lost valid messages, and crashes on damaged JSONL."""
        token = "sk-" + "SyntheticFixture0123456789"
        password = "fixture password"
        path = self.transcript(
            "repair",
            claude_message("user", 'Fix the café test. password="%s"' % password),
            None,
            ["ignored"],
            claude_message("user", 42),
            claude_message("assistant", [
                {"type": "tool_use", "input": {"file_path": "cafe.py"}, "text": "TOOL_NOISE"},
                {"type": "text", "text": "Reproduced the failure using " + token},
            ]),
            tail='\n{"type":',
        )
        original = path.read_bytes()
        code = self.coldsess.code_of("repair")

        status, stdout, stderr = self.cli("brief", code, "--no-llm")
        self.assertEqual(status, 0, stderr)
        folder = self.home / "sessions" / "repair"
        clean = (folder / "clean.md").read_text(encoding="utf-8")
        brief = (folder / "brief.md").read_text(encoding="utf-8")
        for text in (stdout, clean, brief):
            with self.subTest(output=text.splitlines()[0]):
                self.assertIn("Fix the café test. password=[secret]", text)
                self.assertIn("Reproduced the failure using [secret]", text)
                for unwanted in (token, password, "TOOL_NOISE"):
                    self.assertNotIn(unwanted, text)
        self.assertIn("cafe.py", brief)
        self.assertIn("Unreadable transcript lines: 1", brief)
        self.assertEqual(path.read_bytes(), original)
        self.run_process.assert_not_called()

    def test_clean_removes_hidden_text_and_keeps_real_command_arguments(self):
        """Catch hidden Codex context leaks and loss of the real request beside it."""
        path = self.transcript("mixed", {
            "type": "response_item",
            "payload": {
                "type": "message",
                "role": "user",
                "content": [
                    {"type": "input_text", "text": "# AGENTS.md instructions\nHIDDEN_RULES"},
                    {"type": "input_text", "text": (
                        "<command-name>/fix</command-name>"
                        "<environment_context>\nHIDDEN_CONTEXT\n</environment_context>"
                        "<command-args>Fix the login test.</command-args>"
                    )},
                    {"type": "input_text", "text": "<system-reminder>HIDDEN_TAIL"},
                ],
            },
        })

        status, stdout, stderr = self.cli("clean", str(path))
        self.assertEqual(status, 0, stderr)
        self.assertEqual(stdout.strip(), "## HUMAN\nFix the login test.")

    def test_model_brief_marks_invented_quotes(self):
        """Catch unmarked inventions, false flags on exact quotes, and ending leaks."""
        self.transcript("quotes", claude_message("user", "Keep   the old tests."))
        self.model_reply(
            b'## Rules the human set\r\n> "Keep the old tests."\r\n'
            b'> "Delete the old tests."\r\nSTATUS: COMPLETE\r\n'
        )

        status, stdout, stderr = self.cli("brief", "quotes")
        self.assertEqual(status, 0, stderr)
        self.run_process.assert_called_once()
        prompt = self.run_process.call_args.kwargs["input"].decode("utf-8")
        self.assertIn("Keep   the old tests.", prompt)
        brief = (self.home / "sessions" / "quotes" / "brief.md").read_text(encoding="utf-8")
        self.assertIn('> "Keep the old tests."', brief.splitlines())
        self.assertIn('> "Delete the old tests."  [not found word for word]', brief)
        self.assertNotIn("STATUS: COMPLETE", brief)
        self.assertEqual(stdout.strip(), brief.strip())
        self.assertIn("1 quote(s) not found word for word", stderr)

    def test_second_resume_preserves_first_seed(self):
        """Catch two resume commands pointing at a seed overwritten by the second task."""
        self.transcript("resume-case", claude_message("user", "Review the parser."))
        folder = self.home / "sessions" / "resume-case"

        status, first_output, stderr = self.cli(
            "resume", "resume-case", "--no-llm", "--task", "Add parser coverage."
        )
        self.assertEqual(status, 0, stderr)
        seeds = list(folder.glob("seed-*.md"))
        self.assertEqual(len(seeds), 1)
        first = seeds[0]
        before = first.read_bytes()
        self.assertIn(b"Add parser coverage.", before)
        self.assertIn(str(first), first_output)

        status, second_output, stderr = self.cli(
            "resume", "resume-case", "--no-llm", "--task", "Document the parser."
        )
        self.assertEqual(status, 0, stderr)
        other_seeds = set(folder.glob("seed-*.md")) - {first}
        self.assertEqual(len(other_seeds), 1)
        second = other_seeds.pop()
        self.assertEqual(first.read_bytes(), before)
        second_text = second.read_text(encoding="utf-8")
        self.assertIn("Document the parser.", second_text)
        self.assertNotIn("Add parser coverage.", second_text)
        self.assertIn(str(second), second_output)
        self.run_process.assert_not_called()

    def test_ambiguous_names_fail_and_show_both_matches(self):
        """Catch silent selection of one transcript when a name matches two."""
        for name in ("shared-alpha", "shared-beta"):
            self.transcript(name, claude_message("user", "Request from " + name))

        status, stdout, stderr = self.cli("clean", "shared")
        self.assertEqual(status, 1)
        self.assertEqual(stdout, "")
        for text in ("matches 2 sessions", "shared-alpha", "shared-beta"):
            self.assertIn(text, stderr)

    def test_empty_and_unknown_references_do_not_match(self):
        """Catch empty or unknown references resolving to an existing session."""
        self.transcript("existing", claude_message("user", "A valid request."))
        for ref in ("", "missing"):
            with self.subTest(ref=ref):
                status, stdout, stderr = self.cli("clean", ref)
                self.assertEqual(status, 1)
                self.assertEqual(stdout, "")
                self.assertIn("no session matches", stderr)

    def test_empty_transcript_does_not_produce_a_brief(self):
        """Catch garbage and hidden-only records being saved as a conversation."""
        self.transcript(
            "empty", [], claude_message("user", "<permissions>hidden</permissions>"),
            tail="\n{",
        )

        status, stdout, stderr = self.cli("brief", "empty", "--no-llm")
        self.assertEqual(status, 1)
        self.assertEqual(stdout, "")
        self.assertIn("no conversation text", stderr)
        self.assertFalse((self.home / "sessions" / "empty").exists())

    def test_invalid_model_answers_are_never_saved_as_briefs(self):
        """Catch caching of cut-off replies, empty replies, or failed commands."""
        cases = (
            ("cut-off", b"## Goal\nPartial answer", 0, "no final"),
            ("extra-tail", b"Partial\nSTATUS: COMPLETE\nExtra text", 0, "no final"),
            ("empty-answer", b"STATUS: COMPLETE\n", 0, "empty answer"),
            ("failed-command", b"Some text\nSTATUS: COMPLETE\n", 7, "exit 7"),
        )
        for name, reply, returncode, error in cases:
            with self.subTest(case=name):
                self.transcript(name, claude_message("user", "Build the parser."))
                self.model_reply(reply, returncode=returncode)

                status, stdout, stderr = self.cli("brief", name)
                self.assertEqual(status, 1)
                self.assertEqual(stdout, "")
                self.assertIn(error, stderr)
                self.run_process.assert_called_once()
                folder = self.home / "sessions" / name
                self.assertFalse((folder / "brief.md").exists())
                self.assertFalse((folder / "meta.json").exists())

    def test_cut_off_refresh_preserves_previous_brief(self):
        """Catch a failed forced refresh replacing a usable brief or its metadata."""
        self.transcript("refresh", claude_message("user", "Keep the parser working."))
        status, _, stderr = self.cli("brief", "refresh", "--no-llm")
        self.assertEqual(status, 0, stderr)
        folder = self.home / "sessions" / "refresh"
        brief = folder / "brief.md"
        meta = folder / "meta.json"
        previous = (brief.read_bytes(), meta.read_bytes())

        self.model_reply(b"## Goal\nCut off before the final line.")
        status, stdout, stderr = self.cli("brief", "refresh", "--force")
        self.assertEqual(status, 1)
        self.assertEqual(stdout, "")
        self.assertIn("no final", stderr)
        self.run_process.assert_called_once()
        self.assertEqual((brief.read_bytes(), meta.read_bytes()), previous)


if __name__ == "__main__":
    unittest.main()
