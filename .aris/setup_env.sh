#!/usr/bin/env bash
set -euo pipefail

ENV_NAME="aris-medtrace"
PROJECT_ROOT="/home/wyt/code/medtrace-aris"
ENV_FILE="$PROJECT_ROOT/.aris/environment.yml"

eval "$(/home/wyt/anaconda3/bin/conda shell.bash hook)"

if conda env list | awk '{print $1}' | grep -qx "$ENV_NAME"; then
  echo "Conda env already exists: $ENV_NAME"
else
  conda env create -f "$ENV_FILE"
fi

conda activate "$ENV_NAME"
python - <<'PY'
import sys
print("python", sys.executable)
try:
    import torch
    print("torch", torch.__version__)
    print("cuda_available", torch.cuda.is_available())
    print("device_count", torch.cuda.device_count())
    print("torch_cuda", torch.version.cuda)
except Exception as exc:
    print("torch_check_error", repr(exc))
PY
