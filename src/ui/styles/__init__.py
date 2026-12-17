"""공통 Gradio CSS와 실제 CSS·HTML 파일로 관리하는 글꼴 링크를 제공합니다."""

from __future__ import annotations

from pathlib import Path

_STYLE_DIR = Path(__file__).resolve().parent

LUXURY_HEAD = (_STYLE_DIR / "head.html").read_text(encoding="utf-8")
LUXURY_CSS = (
    (_STYLE_DIR / "luxury.css").read_text(encoding="utf-8")
    + "\n"
    + (_STYLE_DIR / "components.css").read_text(encoding="utf-8")
)

__all__ = ["LUXURY_HEAD", "LUXURY_CSS"]
