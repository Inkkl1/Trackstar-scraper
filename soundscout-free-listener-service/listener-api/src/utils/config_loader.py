import json
from pathlib import Path
from typing import Any, Dict, Optional

from .logger import get_logger

BASE_DIR = Path(__file__).resolve().parents[2]
logger = get_logger(__name__)


def _load_json(path: Path) -> Dict[str, Any]:
    with path.open("r", encoding="utf-8") as fh:
        value = json.load(fh)
    if not isinstance(value, dict):
        raise ValueError(f"Configuration must contain a JSON object: {path}")
    return value


def _resolve_config(path: Optional[str], names: tuple[str, ...], label: str) -> Path:
    if path:
        candidate = Path(path).expanduser().resolve()
        if not candidate.is_file():
            raise FileNotFoundError(f"{label} file not found: {candidate}")
        return candidate
    config_dir = BASE_DIR / "configs"
    for name in names:
        candidate = config_dir / name
        if candidate.is_file():
            return candidate
    raise FileNotFoundError(f"Could not find {label} configuration in {config_dir}")


def load_settings(path: Optional[str] = None) -> Dict[str, Any]:
    candidate = _resolve_config(path, ("settings.json", "settings.example.json"), "settings")
    logger.info("Loading settings from %s", candidate)
    return _load_json(candidate)


def load_input(path: Optional[str] = None) -> Dict[str, Any]:
    candidate = _resolve_config(path, ("input.json", "input.example.json"), "input")
    logger.info("Loading input from %s", candidate)
    return _load_json(candidate)
