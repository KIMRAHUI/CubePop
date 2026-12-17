"""탭 01 스테이지용 빈 갤러리와 <model-viewer> GLB 라이트박스를 제공합니다."""

from __future__ import annotations

import base64

from .frame import wrap_in_iframe
from .templates import render_file


def build_empty_sculpture_stage_html(height: int = 700) -> str:
    """3D 모델이 생성되기 전의 정제된 빈 갤러리 스테이지를 반환합니다."""
    return render_file(
        "empty_stage.html",
        height=height,
        top_left="ATELIER VIEWPORT · 360°",
        top_right="EDITION N°01",
        title="3D SCULPTURE GALLERY",
        body_html=(
            "좌측 아틀리에에서 아트토이 이미지를 업로드하고<br/>"
            '<strong style="color:#111111;font-weight:500;">3D 피규어 만들기</strong>를 누르면<br/>'
            "이곳에 360° 인터랙티브 3D 오브제가 전시됩니다."
        ),
        bot_left="360° INTERACTIVE VIEW",
        bot_right="GLB DOWNLOAD",
    )


def _hud_palette(bg_color: str) -> dict[str, str]:
    """배경 밝기에 따라 밝은 또는 어두운 HUD 색상 팔레트를 선택합니다."""
    hex_clean = bg_color.lstrip("#")
    is_dark = False
    if len(hex_clean) == 6:
        try:
            r, g, b = int(hex_clean[0:2], 16), int(hex_clean[2:4], 16), int(hex_clean[4:6], 16)
            is_dark = (0.299 * r + 0.587 * g + 0.114 * b) < 128
        except ValueError:
            is_dark = False

    return {
        "hud_fg": "rgba(255,255,255,0.82)" if is_dark else "rgba(17,17,17,0.72)",
        "hud_bg": "rgba(17,17,17,0.52)" if is_dark else "rgba(255,255,255,0.78)",
        "hud_border": "rgba(255,255,255,0.16)" if is_dark else "rgba(17,17,17,0.12)",
        "rad_highlight": "rgba(255,255,255,0.09)" if is_dark else "rgba(255,255,255,0.65)",
    }


def build_glb_viewer_html(
    glb_bytes: bytes,
    bg_color: str = "#F6F3ED",
    auto_rotate: bool = True,
    exposure: float = 0.85,
    tone_mapping: str = "neutral",
    height: int = 580,
) -> str:
    """고급스러운 에디토리얼 HUD가 적용된 iframe 기반 Google <model-viewer>를 반환합니다."""
    b64 = base64.b64encode(glb_bytes).decode("ascii")
    doc = render_file(
        "glb_viewer.html",
        data_uri=f"data:model/gltf-binary;base64,{b64}",
        auto_attr="auto-rotate" if auto_rotate else "",
        exposure=f"{exposure:.2f}",
        tone_mapping=tone_mapping,
        bg_color=bg_color,
        **_hud_palette(bg_color),
    )
    return wrap_in_iframe(doc, height=height)
