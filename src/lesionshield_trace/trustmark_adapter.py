from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
import random

from PIL import Image


def resolve_device(device: str | None = None) -> str:
    requested = (device or "auto").strip().lower()
    if requested in {"auto", ""}:
        try:
            import torch
        except Exception:
            return "cpu"
        return "cuda" if torch.cuda.is_available() else "cpu"
    if requested.startswith("cuda"):
        try:
            import torch
        except Exception as exc:
            raise RuntimeError(f"CUDA device requested but torch cannot be imported: {exc}") from exc
        if not torch.cuda.is_available():
            raise RuntimeError("CUDA device requested but torch.cuda.is_available() is false")
    return requested


@dataclass
class TrustMarkConfig:
    model_type: str = "Q"
    encoding_mode: str = "binary"
    ecc_mode: str = "BCH_5"
    detect_first: bool = False
    device: str = "auto"
    load_remover: bool = True


class TrustMarkWrapper:
    def __init__(self, tm_module, config: TrustMarkConfig | None = None) -> None:
        config = config or TrustMarkConfig()
        config.device = resolve_device(config.device)
        encoding_type = getattr(tm_module.TrustMark.Encoding, config.ecc_mode)
        self.tm = tm_module.TrustMark(
            verbose=True,
            device=config.device,
            model_type=config.model_type,
            encoding_type=encoding_type,
            loadBBoxDetector=config.detect_first,
            loadRemover=config.load_remover,
        )
        self.config = config

    def payload_bits(self, seed: int = 1234) -> str:
        random.seed(seed)
        capacity = self.tm.schemaCapacity()
        return "".join(random.choice(["0", "1"]) for _ in range(capacity))

    def encode(self, image: Image.Image, payload_bits: str, wm_strength: float = 1.0) -> Image.Image:
        return self.tm.encode(image.convert("RGB"), payload_bits, MODE=self.config.encoding_mode, WM_STRENGTH=wm_strength)

    def decode(self, image: Image.Image) -> tuple[str, bool, int]:
        return self.tm.decode(image.convert("RGB"), MODE=self.config.encoding_mode, DETECTFIRST=self.config.detect_first, ROTATION=False)

    def remove(self, image: Image.Image, wm_strength: float = 1.0) -> Image.Image:
        return self.tm.remove_watermark(image.convert("RGB"), WM_STRENGTH=wm_strength)


def import_trustmark_from_repo(repo_root: str | Path):
    import sys

    repo_root = Path(repo_root)
    python_dir = repo_root / "python"
    model_root = Path(os.environ.get("MEDTRACE_MODEL_ROOT", "/data/wyt/models/medtrace-aris"))
    model_root.mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("XDG_CACHE_HOME", str(model_root / "xdg-cache"))
    os.environ.setdefault("TORCH_HOME", str(model_root / "torch"))
    os.environ.setdefault("HF_HOME", str(model_root / "huggingface"))
    try:
        import trustmark as tm_module  # type: ignore
    except ImportError:
        if str(python_dir) not in sys.path:
            sys.path.insert(0, str(python_dir))
        import trustmark as tm_module  # type: ignore

    return tm_module
