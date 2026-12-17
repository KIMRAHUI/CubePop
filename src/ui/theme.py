"""검정, 아이보리, 스톤 색상을 사용하는 Gradio 테마를 구성합니다."""

from __future__ import annotations

import gradio as gr


def build_luxury_theme() -> gr.themes.Base:
    """CubePop 화면에 적용할 단색 기반 테마를 생성합니다."""
    return gr.themes.Base(
        primary_hue="neutral",
        secondary_hue="stone",
        neutral_hue="stone",
        radius_size=gr.themes.sizes.radius_none,
        font=[gr.themes.GoogleFont("Inter"), gr.themes.GoogleFont("Noto Sans KR"), "sans-serif"],
    ).set(
        body_background_fill="#FFFFFF",
        body_text_color="#111111",
        block_background_fill="#FFFFFF",
        block_border_color="#E5E1D8",
        block_border_width="1px",
        block_label_background_fill="transparent",
        block_label_text_color="#3E3B36",
        block_shadow="none",
        input_background_fill="#FFFFFF",
        input_border_color="#D8D1C4",
        input_border_color_focus="#111111",
        button_primary_background_fill="#111111",
        button_primary_background_fill_hover="#2B2925",
        button_primary_text_color="#FFFFFF",
        button_secondary_background_fill="#FFFFFF",
        button_secondary_background_fill_hover="#111111",
        button_secondary_text_color="#111111",
        button_secondary_text_color_hover="#FFFFFF",
        slider_color="#111111",
        checkbox_background_color_selected="#111111",
        checkbox_border_color_selected="#111111",
    )
