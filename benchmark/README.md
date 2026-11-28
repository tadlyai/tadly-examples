# qwen3.5 on Tadly: measured 2026-11-26

`bench.py` is the exact script we ran. It uses only the Python standard library and reads
the key from `TADLY_API_KEY` (it never prints it). Raw output is in `results/`.

```bash
export TADLY_API_KEY=<your key>
python3 bench.py results/my-run.json
```

Requests went to the public endpoint with an ordinary customer key, one at a time, while
the endpoint was already running.

| Measure | Result | Sample |
|---|---|---|
| Time to first token | 0.57 s median, 0.60 s p90 | 20 runs |
| Output speed | 64.5 tokens per second, median | 20 runs |
| Single tool call with the right function and valid arguments | 30 of 30 | 6 prompts, 5 runs each |
| Short agent task: read a file, fix a bug, run the tests | 10 of 10, 4 steps each | 10 runs |
| Tokens per agent task, prompt and reply | 2,639 median | 10 runs |

**Limits.** This is a small sample. It does not cover many users at once, a cold start or
real coding quality: the agent task was a one-line bug. Speed depends on the GPU that
serves the request, so a rerun can differ. Run it yourself and compare.
