"""독립 HTML 문서를 gr.HTML 내부에 안전하게 렌더링하는 샌드박스 iframe 래퍼를 제공합니다."""

from __future__ import annotations

import html


def wrap_in_iframe(html_doc: str, height: int = 580) -> str:
    """독립 HTML 문서를 Gradio gr.HTML용 샌드박스 srcdoc iframe으로 감쌉니다."""
    escaped = html.escape(html_doc, quote=True)
    return (
        f'<div class="cubepop-stage-frame" style="width:100%;height:{height}px;'
        f'border:1px solid #E5E1D8;background:#FAF8F5;overflow:hidden;box-sizing:border-box;outline:none;">'
        f'<iframe srcdoc="{escaped}" scrolling="no" '
        f'style="width:100%;height:100%;border:none;display:block;overflow:hidden;outline:none;" '
        f'sandbox="allow-scripts allow-downloads" '
        f'loading="eager"></iframe>'
        f"</div>"
    )
