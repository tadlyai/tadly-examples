# Point Claude Code at Tadly. Source this file, or paste it into ~/.zshrc.
# Needs: export TADLY_API_KEY=<your key>  (create one at https://tadly.dev/dashboard/api-keys)
export ANTHROPIC_BASE_URL=https://api.tadly.dev
export ANTHROPIC_AUTH_TOKEN=$TADLY_API_KEY
export ANTHROPIC_MODEL=qwen3.5
# Switch back to your usual model: unset ANTHROPIC_BASE_URL ANTHROPIC_AUTH_TOKEN ANTHROPIC_MODEL
