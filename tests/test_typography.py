"""Linux/Space 환경을 가정한 내장 Noto Sans KR 한글 폰트 로딩 및 굵기 테스트입니다."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from src.reels import typography


def test_bundled_noto_sans_kr_font_exists_with_ofl_license():
    """저장소 내장 Noto Sans KR 폰트와 SIL OFL 라이선스 파일이 함께 있는지 확인합니다."""
    font_path = Path(typography.BUNDLED_KOREAN_FONT)
    assert font_path.exists() and font_path.stat().st_size > 1_000_000
    assert (font_path.parent / "OFL.txt").exists()


def test_load_font_uses_bundled_korean_font_without_windows_fonts(monkeypatch):
    """Windows 시스템 폰트가 없는 Linux 환경에서도 기본 비트맵 폰트로 떨어지지 않고 한글이 그려지는지 확인합니다."""
    monkeypatch.setattr(typography, "FONT_REG_CANDIDATES", [typography.BUNDLED_KOREAN_FONT])
    monkeypatch.setattr(typography, "FONT_BOLD_CANDIDATES", [typography.BUNDLED_KOREAN_FONT])

    f_reg = typography.load_font(36, bold=False)
    f_bold = typography.load_font(36, bold=True)

    default_font = ImageFont.load_default()
    assert isinstance(f_reg, ImageFont.FreeTypeFont)
    assert isinstance(f_bold, ImageFont.FreeTypeFont)
    assert type(f_reg) is not type(default_font) or getattr(f_reg, "path", None) == typography.BUNDLED_KOREAN_FONT

    im_reg = Image.new("L", (320, 80), 0)
    ImageDraw.Draw(im_reg).text((10, 10), "나만의 3D 아트토이", font=f_reg, fill=255)
    im_bold = Image.new("L", (320, 80), 0)
    ImageDraw.Draw(im_bold).text((10, 10), "나만의 3D 아트토이", font=f_bold, fill=255)

    ink_reg = int((np.array(im_reg) > 128).sum())
    ink_bold = int((np.array(im_bold) > 128).sum())
    assert ink_reg > 500
    assert ink_bold > ink_reg
