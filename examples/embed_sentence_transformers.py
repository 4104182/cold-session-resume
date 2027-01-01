#!/usr/bin/env python3
"""COLDSESS_EMBED_CMD with a local model. Nothing leaves the machine after the model is downloaded once.

  pip install sentence-transformers
  export COLDSESS_EMBED_CMD="python3 /path/to/embed_sentence_transformers.py"

Default model: intfloat/multilingual-e5-small. Another one: add its name to the command.
E5 models need the words "query: " and "passage: " in front of the text; other models do not.
"""
import contextlib
import json
import sys

from sentence_transformers import SentenceTransformer

def _reject_json_constant(value):
    raise ValueError('Non-finite JSON constant not allowed: %s' % value)


name = sys.argv[1] if len(sys.argv) > 1 else 'intfloat/multilingual-e5-small'
request = json.loads(sys.stdin.buffer.read().decode('utf-8'), parse_constant=_reject_json_constant)
prefix = request['kind'] + ': ' if 'e5' in name.lower() else ''
with contextlib.redirect_stdout(sys.stderr):          # libraries print progress; stdout must stay pure JSON
    model = SentenceTransformer(name)
    vectors = model.encode([prefix + t for t in request['texts']], normalize_embeddings=True)
print(json.dumps([[round(float(x), 6) for x in v] for v in vectors], allow_nan=False))
