#!/usr/bin/env bash
# One chat completion with curl. Needs TADLY_API_KEY in the environment.
set -euo pipefail
curl -sS https://api.tadly.dev/v1/chat/completions \
  -H "Authorization: Bearer $TADLY_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"model": "qwen3.5", "messages": [{"role": "user", "content": "Say hello in five words."}]}'
