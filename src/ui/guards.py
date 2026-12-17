"""세 스튜디오 탭에서 공통으로 사용하는 입력 검증 도우미입니다.

손상되거나 지나치게 큰 파일, 잘못된 색상 코드와 허용 범위를 벗어난 값으로 인해
Gradio 콜백이 중단되지 않도록 확인하고 사용자에게 한국어 안내를 반환합니다.
"""

from __future__ import annotations

import io
import json
import logging
import os
import re
from pathlib import Path
from typing import Optional

from PIL import Image, ImageOps

from .library import remove_white_background

logger = logging.getLogger("cubepop.ui.guards")

_HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
_IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
_MODEL_EXTS = {".glb", ".gltf"}


def validate_image_file(
    filepath: Optional[str],
    max_mb: float = 20.0,
) -> tuple[Optional[bytes], Optional[str]]:
    """업로드한 이미지 파일을 읽고 유효성을 확인합니다.

    유효하면 ``(이미지 데이터, None)``, 파일이 없으면 ``(None, None)``,
    손상되었거나 지원하지 않는 형식이면 ``(None, 한국어 오류 메시지)``를 반환합니다.
    """
    if not filepath:
        return None, None
    path_str = str(filepath)
    if not os.path.exists(path_str) or not os.path.isfile(path_str):
        return None, "업로드된 이미지 파일을 찾을 수 없습니다. 다시 드래그해 올려주세요."

    try:
        size_mb = os.path.getsize(path_str) / (1024 * 1024)
    except OSError:
        return None, "파일 정보를 읽을 수 없습니다. 다른 이미지를 올려주세요."

    if size_mb <= 0:
        return None, "빈 파일(0 바이트)입니다. 정상적인 PNG · JPG · WEBP 이미지를 올려주세요."
    if size_mb > max_mb:
        return None, f"이미지 용량이 너무 큽니다 ({size_mb:.1f}MB). {int(max_mb)}MB 이하 파일을 사용해 주세요."

    try:
        raw = Path(path_str).read_bytes()
        with Image.open(io.BytesIO(raw)) as img:
            img.verify()
        # CMYK, 16비트, 애니메이션 등 특수 모드는 다시 열어 필요하면 PNG 데이터로 정규화합니다.
        with Image.open(io.BytesIO(raw)) as img2:
            w, h = img2.size
            if w < 16 or h < 16:
                return None, f"이미지 해상도가 너무 작습니다 ({w}×{h}px). 최소 64px 이상 이미지를 올려주세요."
            if img2.mode not in ("RGB", "RGBA"):
                conv = ImageOps.exif_transpose(img2).convert("RGBA")
                buf = io.BytesIO()
                conv.save(buf, format="PNG")
                raw = buf.getvalue()
        return raw, None
    except Exception as exc:
        logger.warning("Invalid image upload (%s): %s", path_str, exc)
        return (
            None,
            "손상되었거나 지원하지 않는 이미지 형식입니다. 정상적인 PNG · JPG · WEBP 파일을 바로 다시 드래그해 교체하세요.",
        )


def validate_reels_asset(
    filepath: Optional[str],
    max_mb: float = 60.0,
) -> tuple[Optional[str], Optional[str]]:
    """릴스 스튜디오에서 사용할 GLB, GLTF 또는 이미지 파일을 확인합니다.

    ``(자산 종류, 오류 메시지)``를 반환하며 자산 종류는 ``'glb'`` 또는 ``'image'``입니다.
    """
    if not filepath or not os.path.exists(str(filepath)):
        return None, "먼저 01단계에서 3D 모델(.GLB) 또는 이미지를 선택·업로드해 주세요."

    p = Path(str(filepath))
    ext = p.suffix.lower()
    try:
        size_mb = p.stat().st_size / (1024 * 1024)
    except OSError:
        return None, "파일을 읽을 수 없습니다. 다시 업로드해 주세요."

    if size_mb <= 0:
        return None, "빈 파일입니다. 정상적인 .GLB 또는 이미지 파일을 올려주세요."
    if size_mb > max_mb:
        return None, f"파일 용량이 너무 큽니다 ({size_mb:.1f}MB). {int(max_mb)}MB 이하 파일을 사용해 주세요."

    if ext in _MODEL_EXTS:
        try:
            head = p.read_bytes()[:16]
            if ext == ".glb" and not head.startswith(b"glTF"):
                return None, "손상된 .GLB 파일입니다. CubePop에서 내보낸 정상 .GLB 파일을 올려주세요."
            if ext == ".gltf":
                json.loads(p.read_text(encoding="utf-8"))
            return "glb", None
        except Exception as exc:
            logger.warning("Invalid 3D asset (%s): %s", p, exc)
            return None, "3D 모델 파일을 읽을 수 없습니다. 정상적인 .GLB 파일을 올려주세요."

    if ext in _IMAGE_EXTS:
        _, err = validate_image_file(str(p), max_mb=min(max_mb, 25.0))
        return ("image", None) if not err else (None, err)

    return None, f"지원하지 않는 파일 형식({ext or '알 수 없음'})입니다. .GLB 또는 PNG · JPG · WEBP 파일을 올려주세요."


def safe_remove_white_background(image_bytes: bytes, threshold: int = 238) -> bytes:
    """흰색 배경을 제거하고 Pillow 오류가 발생하면 원본 이미지 데이터를 반환합니다."""
    try:
        clamped = max(180, min(254, int(threshold)))
        return remove_white_background(image_bytes, threshold=clamped)
    except Exception as exc:
        logger.warning("White background removal failed; using original image: %s", exc)
        return image_bytes


def sanitize_hex_color(value: Optional[str], fallback: str = "#FAF8F5") -> str:
    """유효한 #RRGGBB 색상 코드 또는 대체 색상 코드를 반환합니다."""
    if isinstance(value, str):
        v = value.strip()
        if _HEX_RE.match(v):
            return v
    return fallback


def clamp_float(value: object, lo: float, hi: float, default: float) -> float:
    """UI 입력을 실수로 변환하고 지정한 최솟값과 최댓값 범위로 제한합니다."""
    try:
        num = float(value)
        if num != num:  # NaN 여부를 확인합니다.
            return default
        return max(lo, min(hi, num))
    except (TypeError, ValueError):
        return default
