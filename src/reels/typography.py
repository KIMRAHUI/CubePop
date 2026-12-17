"""내장 Noto Sans KR(Linux/Space 호환)과 Windows 맑은 고딕 폴백을 사용하는 한글 타이포그래피 도우미."""

from __future__ import annotations

import os
from typing import Tuple

from PIL import ImageDraw, ImageFont

from ..config import PROJECT_ROOT

BUNDLED_KOREAN_FONT = str(PROJECT_ROOT / "assets" / "fonts" / "NotoSansKR-Variable.ttf")

FONT_BOLD_CANDIDATES = [
    BUNDLED_KOREAN_FONT,
    r"C:\Windows\Fonts\malgunbd.ttf",
    r"C:\Windows\Fonts\NanumGothicBold.ttf",
    r"C:\Windows\Fonts\gulim.ttc",
]
FONT_REG_CANDIDATES = [
    BUNDLED_KOREAN_FONT,
    r"C:\Windows\Fonts\malgun.ttf",
    r"C:\Windows\Fonts\NanumGothic.ttf",
    r"C:\Windows\Fonts\gulim.ttc",
]


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    """요청한 굵기와 크기의 한글 폰트를 내장 Noto Sans KR 우선으로 불러옵니다."""
    candidates = FONT_BOLD_CANDIDATES if bold else FONT_REG_CANDIDATES
    for path in candidates:
        if os.path.exists(path):
            try:
                font = ImageFont.truetype(path, size=size)
                if path == BUNDLED_KOREAN_FONT:
                    try:
                        font.set_variation_by_axes([700 if bold else 400])
                    except Exception:
                        pass
                return font
            except Exception:
                continue
    return ImageFont.load_default()


def draw_text_centered(
    draw: ImageDraw.ImageDraw,
    text: str,
    cx: int,
    y: int,
    font: ImageFont.FreeTypeFont,
    fill: Tuple[int, int, int, int],
) -> int:
    """텍스트를 지정한 가로 중심 위치에 그린 뒤 텍스트 높이를 반환합니다."""
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    draw.text((cx - tw // 2, y), text, font=font, fill=fill)
    return th
