#!/usr/bin/env bash
set -euo pipefail
export PATH="$HOME/.local/bin:/usr/lib/wsl/lib:$PATH"
if [[ ${1:-} == status ]]; then
    echo wsl-ok
    if card=$(nvidia-smi --query-gpu=name --format=csv,noheader -i 0 2>/dev/null); then
        echo "card=$card"
        if [[ -x "$HOME/.local/share/selecta2-gpu-win-v1/bin/python" ]]; then echo cuda-ok; fi
    fi
    if [[ -x "$HOME/.local/share/selecta2-cpu-win-v1/bin/python" ]]; then echo cpu-ok; fi
    exit 0
fi
device=gpu
if [[ ${2:-} == cpu ]]; then device=cpu; fi
envdir="$HOME/.local/share/selecta2-$device-win-v1"
if [[ ${1:-} == setup ]]; then
    if [[ $device == gpu ]]; then
        nvidia-smi --query-gpu=name,driver_version --format=csv || { echo "Missing NVIDIA GPU or WSL driver."; exit 1; }
    fi
    if ! command -v ffmpeg >/dev/null || ! command -v ffprobe >/dev/null || ! command -v curl >/dev/null; then
        sudo apt-get update
        sudo apt-get install -y ffmpeg curl ca-certificates
    fi
    if ! command -v uv >/dev/null; then
        curl -LsSf https://astral.sh/uv/install.sh | sh
    fi
    if [[ ! -x "$envdir/bin/python" ]]; then
        uv venv --python 3.14 "$envdir"
    fi
    uv pip install --python "$envdir/bin/python" -r "$device-requirements.txt"
elif [[ ! -x "$envdir/bin/python" ]]; then
    echo "Run analysis setup first." >&2
    exit 1
fi
exec "$envdir/bin/python" -u gpu_worker.py "$@"

