"""탭 콜백에서 사용하는 로컬 작업 라이브러리와 이미지 처리 도우미입니다."""

from __future__ import annotations

import base64
import io
import os
import secrets
import time
from typing import Optional

from PIL import Image

from ..config import EXPORT_DIR, LIBRARY_DIR

_LIBRARY_SUFFIXES = (".glb", ".gltf", ".png", ".jpg", ".jpeg", ".webp")
EXPORT_TTL_SEC = 3600  # keep downloadable exports for 1 hour so concurrent users never collide


# ---------------------------------------------------------------------------
# 릴스 스튜디오에서 선택할 로컬 작업물
# ---------------------------------------------------------------------------
def list_local_library_assets() -> list[str]:
    """릴스 스튜디오에서 사용할 로컬 GLB 모델과 이미지 목록을 반환합니다."""
    items: list[tuple[float, str]] = []
    seen: set[str] = set()
    for folder in (LIBRARY_DIR, EXPORT_DIR):
        if not folder.exists():
            continue
        for p in folder.iterdir():
            if not p.is_file():
                continue
            if p.suffix.lower() not in _LIBRARY_SUFFIXES:
                continue
            if p.name.endswith("_6views.png") or p.name.startswith("test_") or p.name.endswith("_im_raw.glb"):
                continue
            key = str(p.resolve())
            if key not in seen:
                seen.add(key)
                items.append((p.stat().st_mtime, p.name))
    items.sort(key=lambda x: x[0], reverse=True)
    return [name for _, name in items[:40]]


def resolve_library_asset_path(name: Optional[str]) -> Optional[str]:
    """라이브러리 자산 이름에 해당하는 파일 경로를 찾습니다."""
    if not name:
        return None
    for folder in (LIBRARY_DIR, EXPORT_DIR):
        p = folder / name
        if p.exists() and p.is_file():
            return str(p)
    return None


def prune_expired_exports(suffix: str, max_age_sec: int = EXPORT_TTL_SEC) -> None:
    """활성 사용자 파일을 건드리지 않고 만료(1시간 초과)된 내보내기 파일만 정리합니다."""
    now = time.time()
    for old in EXPORT_DIR.glob(f"*{suffix}"):
        try:
            if (now - old.stat().st_mtime) > max_age_sec:
                old.unlink()
        except OSError:
            pass


def _safe_stem(base_name: str, fallback: str = "cubepop_edition") -> str:
    """파일 이름에 사용할 수 없는 문자를 밑줄로 바꾸고 빈 이름에는 대체값을 사용합니다."""
    stem = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in base_name).strip("_")
    return stem or fallback


def save_glb_export(glb_bytes: bytes, base_name: str) -> str:
    """사용자별 추측 불가능한 랜덤 토큰으로 GLB를 저장하고 1시간 지난 파일만 정리합니다."""
    prune_expired_exports(".glb")
    token = secrets.token_hex(6)
    out_path = EXPORT_DIR / f"{_safe_stem(base_name)}_{token}.glb"
    out_path.write_bytes(glb_bytes)
    return str(out_path)


def allocate_reels_export_path(base_name: str) -> str:
    """1시간 지난 MP4를 정리하고 새 릴스용 고유 파일 경로를 반환합니다."""
    prune_expired_exports(".mp4")
    token = secrets.token_hex(6)
    return str(EXPORT_DIR / f"{_safe_stem(base_name, 'cubepop')}_reels_{token}.mp4")


def save_pattern_export(img: Image.Image, prefix: str = "ai_pattern") -> str:
    """AI로 생성한 패키지 패턴 PNG를 랜덤 토큰 파일명으로 저장하고 만료 파일을 정리합니다."""
    prune_expired_exports(".png")
    token = secrets.token_hex(6)
    out_path = EXPORT_DIR / f"{_safe_stem(prefix, 'ai_pattern')}_{token}.png"
    img.save(out_path, format="PNG")
    return str(out_path)


# ---------------------------------------------------------------------------
# 이미지 처리 도우미
# ---------------------------------------------------------------------------
def read_image_bytes(filepath: Optional[str]) -> Optional[bytes]:
    """파일 경로에서 이미지 데이터를 읽고, 경로가 유효하지 않으면 None을 반환합니다."""
    if not filepath or not os.path.exists(filepath):
        return None
    with open(filepath, "rb") as f:
        return f.read()


def remove_white_background(image_bytes: bytes, threshold: int = 238) -> bytes:
    """Pillow를 사용해 이미지의 흰색 배경을 투명하게 바꿉니다."""
    img = Image.open(io.BytesIO(image_bytes)).convert("RGBA")
    pixels = img.getdata()
    new_pixels = [
        (r, g, b, 0) if (r >= threshold and g >= threshold and b >= threshold) else (r, g, b, a)
        for r, g, b, a in pixels
    ]
    img.putdata(new_pixels)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def to_data_url(image_bytes: bytes, mime: str = "image/png") -> str:
    """이미지 데이터를 Base64 형식의 data URL로 변환합니다."""
    b64 = base64.b64encode(image_bytes).decode("ascii")
    return f"data:{mime};base64,{b64}"
