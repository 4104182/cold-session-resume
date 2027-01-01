#!/usr/bin/env python3
"""COLDSESS_EMBED_CMD through a local Ollama server, standard library only.

  ollama pull nomic-embed-text
  export COLDSESS_EMBED_CMD="python3 /path/to/embed_ollama.py nomic-embed-text"
"""
import json
import os
import sys
import urllib.request

def _reject_json_constant(value):
    raise ValueError('Non-finite JSON constant not allowed: %s' % value)


model = sys.argv[1] if len(sys.argv) > 1 else 'nomic-embed-text'
request = json.loads(sys.stdin.buffer.read().decode('utf-8'), parse_constant=_reject_json_constant)
# nomic models are trained with these two prefixes; other models get the plain text
prefix = {'query': 'search_query: ', 'passage': 'search_document: '}[request['kind']] if 'nomic' in model else ''
url = os.environ.get('OLLAMA_HOST', 'http://localhost:11434').rstrip('/') + '/api/embed'
body = json.dumps({'model': model, 'input': [prefix + t for t in request['texts']]}, allow_nan=False).encode('utf-8')
with urllib.request.urlopen(urllib.request.Request(url, body, {'Content-Type': 'application/json'}), timeout=600) as reply:
    print(json.dumps(json.load(reply, parse_constant=_reject_json_constant)['embeddings'], allow_nan=False))
