# Tadly endpoint examples

Use these examples with a supported Hugging Face model deployed on your dedicated GPU endpoint.
The smoke check uses the endpoint URL, API key, and model ID shown for that endpoint.

| Folder | What it checks |
|---|---|
| [`endpoint-smoke/`](endpoint-smoke) | A CI check for `/models` and one OpenAI-compatible chat completion, including endpoint wake-up retries |

Start with the [dedicated GPU quickstart](https://tadly.dev/docs/own-gpu/quickstart). The check does not promise how long a sleeping endpoint takes to wake.

## License

MIT
