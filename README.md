# Tadly examples

Working configs for using [Tadly](https://tadly.dev), an OpenAI- and Anthropic-compatible
API for open-weight models, from coding agents, SDKs and CI. The main model is `qwen3.5`.

Every example reads your key from `TADLY_API_KEY`. Create one at
https://tadly.dev/dashboard/api-keys.

| Folder | What it is |
|---|---|
| [`claude-code/`](claude-code/tadly.sh) | Three environment variables that point Claude Code at Tadly |
| [`codex/`](codex/config.toml) | `~/.codex/config.toml` provider block (Responses API) |
| [`opencode/`](opencode/opencode.json) | `opencode.json` provider; run `opencode -m tadly/qwen3.5` |
| [`python/`](python/openai_sdk.py) | Chat and a tool call through the OpenAI Python SDK |
| [`curl/`](curl/chat.sh) | One request with curl |
| [`github-actions/`](github-actions) | A pull-request review job for CI |
| [`endpoint-smoke/`](endpoint-smoke) | A smoke test for an OpenAI-compatible endpoint, awake or asleep |
| [`benchmark/`](benchmark) | The script and raw results behind our published numbers |

For OpenClaw, use the provider plugin at
[tadlyai/openclaw-tadly](https://github.com/tadlyai/openclaw-tadly).

## Good to know

- Base URL: `https://api.tadly.dev/v1` for OpenAI-style clients, `https://api.tadly.dev`
  for Anthropic-style clients such as Claude Code.
- Tool calling and streaming work on `qwen3.5`. Its context is 128K tokens.
- When you hit a usage limit the API returns HTTP 429 with the time the limit resets, so
  unattended jobs can wait and retry.
- qwen3.5 is a good-enough open model, not a frontier one. Use it for routine work: tests,
  small fixes, boilerplate, CI checks.

Docs: https://tadly.dev/docs · Prices: https://tadly.dev/pricing · Errors and limits:
https://tadly.dev/docs/errors

## License

MIT
