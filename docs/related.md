# Related: which other sessions touched this

**The pain.** You continue one session and break what another one built, because nobody told you they share a file.

```bash
python3 coldsess.py related 95076
```

```
73513  Send a receipt by email after a refund.
    same files: refund.py
```

**How it works.** `index` remembers the file names each session opened or mentioned. Sessions with the same file are linked, and a rare file counts more. A file that 20 or more other sessions also mention (README.md, package.json) is ignored, because it says nothing.

**Limits.** Only names are compared, without folders. Two projects with their own `pay.py` look related. Run `index` first; a session that is not indexed gives an error, not an empty answer.

**Undo.** Nothing is written.
