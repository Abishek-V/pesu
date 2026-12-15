#!/bin/sh
# One-command install for Pesu. Run from the repo root:
#   ./scripts/install.sh              # install, then download the default models (~4 GB)
#   ./scripts/install.sh --no-models  # install only; models download on first use
# Installs uv if it's missing, installs the exact versions in uv.lock, and checks that
# `pesu` runs. Safe to re-run.
set -eu

models=1
for arg in "$@"; do
    case $arg in
        --no-models) models=0 ;;
        -h | --help) sed -n '2,6p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "unknown option: $arg (try --help)" >&2; exit 2 ;;
    esac
done

cd "$(dirname "$0")/.."

if [ "$(uname -s)" != "Darwin" ] || [ "$(uname -m)" != "arm64" ]; then
    echo "Pesu needs macOS on Apple Silicon (M1 or later)." >&2
    exit 1
fi

if ! command -v uv >/dev/null 2>&1; then
    echo "==> Installing uv (https://docs.astral.sh/uv/)"
    curl -LsSf https://astral.sh/uv/install.sh | sh
    PATH="$HOME/.local/bin:$PATH"
    export PATH
fi

echo "==> Installing Pesu and its locked dependencies"
uv sync --frozen --no-dev

echo "==> Checking the install"
echo "pesu $(uv run --frozen --no-dev pesu version)"

if [ "$models" = 1 ]; then
    echo "==> Downloading models to ~/.cache/huggingface (skip with --no-models)"
    uv run --frozen --no-dev python - <<'PY'
from huggingface_hub import snapshot_download

from pesu.config import load_config

cfg = load_config()
repos = [cfg.mlx_model if cfg.transcriber == "mlx" else cfg.hf_model, cfg.english_model]
for repo in repos:
    print(f"    {repo}", flush=True)
    snapshot_download(repo)
PY
fi

cat <<'EOF'

Done. Next:
  1. In System Settings > Privacy & Security, enable your terminal app under
     Microphone, Accessibility and Input Monitoring, then quit and reopen it.
  2. Run:  uv run pesu listen
EOF
