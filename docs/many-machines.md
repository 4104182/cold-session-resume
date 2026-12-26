# Sessions of several computers in one place

**The pain.** The session you need is on the laptop, and you are at the desktop.

The tool does not copy anything between machines. Use any file sync, and point it at the folder:

```
laptop   ~/.claude/projects  ->  desktop  ~/sessions-all/laptop
desktop  export COLDSESS_ROOTS="$HOME/sessions-all"
```

On Windows separate several folders with `;`, elsewhere with `:`. When the same session exists twice, the larger file is used, because transcripts only grow.

## What we learned with Syncthing

- Make the laptop folder **Send Only** and the desktop copy **Receive Only**.
- On a Receive Only folder never press **Revert Local Changes**: it deletes files the sender does not have, which includes old sessions the sender already cleaned up. Turn on file versioning on the receiving side before you need it.
- Send only `*.jsonl`. The folder next to them can hold settings and other private files.

## Limits

- `resume` prints a note when the old project folder does not exist on this computer, and starts in the current folder instead.
- Transcripts contain everything you said and everything the agent read. Sync them only between your own machines.

**Undo.** Remove the folder from `COLDSESS_ROOTS`.
