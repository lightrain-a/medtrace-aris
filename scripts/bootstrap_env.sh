#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV_PATH="${PROJECT_ROOT}/.venv-medtrace"
PYTHON_BIN="${PYTHON_BIN:-python3}"
export MEDTRACE_DATA_ROOT="${MEDTRACE_DATA_ROOT:-/data/wyt/datasets/medtrace-aris}"
export MEDTRACE_MODEL_ROOT="${MEDTRACE_MODEL_ROOT:-/data/wyt/models/medtrace-aris}"

mkdir -p "${MEDTRACE_DATA_ROOT}" "${MEDTRACE_MODEL_ROOT}"

if [[ ! -d "${VENV_PATH}" ]]; then
  "${PYTHON_BIN}" -m venv "${VENV_PATH}"
fi

source "${VENV_PATH}/bin/activate"
python -m pip install --upgrade pip setuptools wheel
TORCH_INDEX_URL="${TORCH_INDEX_URL:-https://download.pytorch.org/whl/cu121}"
python -m pip install --index-url "${TORCH_INDEX_URL}" torch==2.1.2 torchvision==0.16.2
python -m pip install -r "${PROJECT_ROOT}/requirements-trustmark-prototype.txt" --no-deps
python -m pip install invisible-watermark==0.2.0 PyWavelets==1.8.0

echo "Environment ready at ${VENV_PATH}"
echo "MEDTRACE_DATA_ROOT=${MEDTRACE_DATA_ROOT}"
echo "MEDTRACE_MODEL_ROOT=${MEDTRACE_MODEL_ROOT}"
python - <<'PY'
import sys
import os
print("python", sys.executable)
print("MEDTRACE_DATA_ROOT", os.environ.get("MEDTRACE_DATA_ROOT"))
print("MEDTRACE_MODEL_ROOT", os.environ.get("MEDTRACE_MODEL_ROOT"))
try:
    import torch
    print("torch", torch.__version__)
    print("cuda_available", torch.cuda.is_available())
except Exception as exc:
    print("torch_check_error", repr(exc))
PY
