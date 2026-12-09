# Endpoint smoke test for CI

Checks that an OpenAI-compatible endpoint (for example your own tadly dedicated GPU endpoint)
answers `GET /models` and one short chat completion. Stdlib Python only.

## Set up (about five minutes)

1. Copy `smoke.py` to `.github/scripts/` and `.github/workflows/endpoint-smoke.yml` to the same path in your repo.
2. Add a repository secret `ENDPOINT_API_KEY` (your endpoint's API key) and a repository variable `ENDPOINT_URL` (the endpoint's base URL, ending in `/v1`).
3. Run the workflow from the Actions tab (`workflow_dispatch`). It also runs daily by cron; delete that trigger if you don't want it.

Locally: `ENDPOINT_API_KEY=... python3 smoke.py --url https://your-endpoint/v1`

## Settings

| Setting | Flag / env | Default |
|---|---|---|
| Total time to keep trying | `--wake-timeout` / `WAKE_TIMEOUT` | 300 s |
| Time per request | `--request-timeout` / `REQUEST_TIMEOUT` | 60 s |
| Pause between tries | `--interval` | 5 s |
| Model id | `--model` / `ENDPOINT_MODEL` | first id from `/models` |

## Sleeping endpoints

A dedicated endpoint can sleep when idle and wake on the next call; that call may wait while the GPU
starts. How long depends on the model and the GPU, so this script makes no promise: it retries on
502/503/504 and connection errors until `--wake-timeout`, then fails. Set the timeout from what you see
for your own endpoint.

## Exit codes

`0` ok · `1` key rejected (401/403, no retry) · `2` timed out (message says what to change) · `3` any other failure.
The key is read from the environment only and is replaced with `***` in anything printed.

## Tests

`python3 -m unittest` (local fake server: awake, wakes after 503s, timeout, auth failure, redaction).
