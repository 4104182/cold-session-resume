# Session codes: a name you can say out loud

**The pain.** Sessions are named `3f0c1a52-7d1e-4c0b-9a51-0d6f2b7c1a01`. You cannot dictate that, type it on a phone or remember it for a minute.

```bash
python3 coldsess.py list -n 4
```

```
code   quiet  size KB  context  brief  first request
95076     9d       21   181904  no     Customers of the tea shop are charged twice when they press
73513    30d       10   181904  no     Send a receipt by email after a refund.
51801    55d        0   181904  no     My tomato seedlings look tall and thin, how do I keep them s
17923    70d        0        ?  no     Write a script that copies my photos to the external disk ev
```

- `quiet`: time since the last record.
- `context`: tokens in the last request, as the agent recorded it. This is roughly what continuing the old session sends again.
- `brief`: `yes`, `no`, or `old` when the session changed after the brief was written.

**How it works.** The code is computed from the session id with SHA-256. There is no registry to lose, and every computer gets the same code for the same session. The first digit is never 0, because a leading zero gets lost when spoken.

**Limits.** There are 90,000 codes, so two sessions can share one. The tool then prints both ids and asks for a longer id. It never picks one for you. With a few hundred sessions this is rare. On a machine with 43,932 sessions, 7,727 codes were shared, so there use the start of the id.

**Undo.** Nothing is written.
