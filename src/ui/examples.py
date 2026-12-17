"""데모 모드(CUBEPOP_DEMO=1)에서 examples/ 폴더의 예시 3D 모델(.glb)과 썸네일(.png)을 불러옵니다."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from ..config import EXAMPLES_DIR

_THUMB_SUFFIXES = (".png", ".jpg", ".jpeg", ".webp")


@dataclass(frozen=True)
class ExampleAsset:
    """예시 갤러리 항목 하나의 표시 이름, 썸네일 경로, GLB 경로를 담습니다."""

    label: str
    thumb_path: Path
    glb_path: Path


def list_example_assets(examples_dir: Optional[Path] = None) -> list[ExampleAsset]:
    """폴더에서 같은 이름의 썸네일과 짝을 이루는 예시 .glb 목록을 이름순으로 반환합니다."""
    root = examples_dir or EXAMPLES_DIR
    if not root.exists() or not root.is_dir():
        return []

    assets: list[ExampleAsset] = []
    for glb_path in sorted(root.glob("*.glb")):
        thumb = _find_matching_thumb(glb_path)
        if thumb is None:
            continue
        label = glb_path.stem.replace("_", " ").replace("-", " ").strip() or glb_path.stem
        assets.append(ExampleAsset(label=label, thumb_path=thumb, glb_path=glb_path))
    return assets


def _find_matching_thumb(glb_path: Path) -> Optional[Path]:
    """GLB와 같은 이름(stem)의 이미지 썸네일을 찾아 반환합니다."""
    for ext in _THUMB_SUFFIXES:
        candidate = glb_path.with_suffix(ext)
        if candidate.exists() and candidate.is_file():
            return candidate
    return None
