"""Ask the model to review a pull request diff. Stdlib only, for CI.

Reads the diff from stdin and prints a short review. Exits non-zero only on an
API error, so a review never blocks a merge by itself.
"""
import json
import os
import sys
import urllib.error
import urllib.request

diff = sys.stdin.read()[:60000]
body = {
    "model": os.environ.get("TADLY_MODEL", "qwen3.5"),
    "max_tokens": 800,
    "messages": [
        {"role": "system", "content": "You review code diffs. List real bugs and risky changes only, most important first. Say 'No issues found.' if there are none."},
        {"role": "user", "content": diff or "(empty diff)"},
    ],
}
req = urllib.request.Request(
    "https://api.tadly.dev/v1/chat/completions",
    data=json.dumps(body).encode(),
    headers={"Authorization": "Bearer " + os.environ["TADLY_API_KEY"], "Content-Type": "application/json"},
)
try:
    with urllib.request.urlopen(req, timeout=180) as r:
        print(json.load(r)["choices"][0]["message"]["content"])
except urllib.error.HTTPError as e:
    # 429 means a usage limit was hit; the body says when it resets.
    print(f"Tadly API error {e.code}: {e.read().decode()[:500]}", file=sys.stderr)
    sys.exit(1)
