"""Smoke-test an OpenAI-compatible endpoint from CI. Stdlib only.

Checks that the endpoint answers GET /models and one short chat completion.
An endpoint that is asleep may take a while to answer the first call, so the
total wait is a setting (--wake-timeout), not a promise: pick a number that
suits your pipeline. The key is read from the environment and never printed.

Exit codes: 0 ok, 1 auth failed, 2 timed out, 3 other failure.
"""
import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request

OK, AUTH, TIMEOUT, FAIL = 0, 1, 2, 3
# Statuses an endpoint returns while its GPU is starting; worth retrying.
WARMING = {502, 503, 504}


def redact(text, key):
    """Remove the key (and any Bearer token) from text before it is logged."""
    if key:
        text = text.replace(key, "***")
    return text


def call(url, key, payload, timeout):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(
        url, data=data, headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def run(base_url, key, model, wake_timeout, request_timeout, interval, log=print):
    """Return (exit_code, message). Retries only while the endpoint looks like it is starting."""
    base = base_url.rstrip("/")
    deadline = time.monotonic() + wake_timeout
    started = time.monotonic()
    attempt = 0
    last = "no response"
    while True:
        attempt += 1
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return TIMEOUT, (
                f"timed out after {wake_timeout:.0f}s ({attempt - 1} tries); last: {last}. "
                "If the endpoint was asleep, raise --wake-timeout or wake it first in the dashboard."
            )
        t = max(1.0, min(request_timeout, remaining))
        try:
            if not model:
                models = call(base + "/models", key, None, t)
                ids = [m.get("id") for m in models.get("data", []) if m.get("id")]
                if not ids:
                    return FAIL, "GET /models returned no models; pass --model."
                model = ids[0]
                log(f"model: {model}")
            out = call(
                base + "/chat/completions",
                key,
                {"model": model, "max_tokens": 8, "messages": [{"role": "user", "content": "Reply with: ok"}]},
                t,
            )
            text = out["choices"][0]["message"].get("content") or ""
            took = time.monotonic() - started
            return OK, f"ok after {took:.1f}s, {attempt} tries; reply: {text.strip()[:40]!r}"
        except urllib.error.HTTPError as e:
            body = e.read().decode(errors="replace")[:300]
            e.close()
            if e.code in (401, 403):
                return AUTH, f"HTTP {e.code}: the endpoint rejected the API key. Check the secret and that it belongs to this endpoint."
            if e.code in WARMING:
                last = f"HTTP {e.code} (endpoint starting?)"
            else:
                return FAIL, f"HTTP {e.code}: {body}"
        except (TimeoutError, urllib.error.URLError, OSError) as e:
            last = f"{type(e).__name__}: {getattr(e, 'reason', e)}"
        except (KeyError, IndexError, ValueError):
            return FAIL, "the endpoint answered, but not in OpenAI chat-completions format."
        log(f"try {attempt}: {last}; retrying in {interval:.0f}s")
        time.sleep(min(interval, max(0.0, deadline - time.monotonic())))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--url", default=os.environ.get("ENDPOINT_URL"), help="base URL ending in /v1 (or ENDPOINT_URL)")
    p.add_argument("--model", default=os.environ.get("ENDPOINT_MODEL"), help="model id; default: first from /models")
    p.add_argument("--wake-timeout", type=float, default=float(os.environ.get("WAKE_TIMEOUT", 300)), help="total seconds to keep trying")
    p.add_argument("--request-timeout", type=float, default=float(os.environ.get("REQUEST_TIMEOUT", 60)), help="seconds per request")
    p.add_argument("--interval", type=float, default=5, help="seconds between retries")
    a = p.parse_args(argv)
    key = os.environ.get("ENDPOINT_API_KEY", "")
    if not a.url or not key:
        print("set ENDPOINT_URL (or --url) and ENDPOINT_API_KEY", file=sys.stderr)
        return FAIL
    code, msg = run(a.url, key, a.model, a.wake_timeout, a.request_timeout, a.interval,
                    log=lambda s: print(redact(s, key), flush=True))
    print(("PASS " if code == OK else "FAIL ") + redact(msg, key), file=sys.stdout if code == OK else sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
