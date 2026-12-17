"""헤더, 세 개 탭, 푸터와 탭 간 연동을 포함하는 최상위 Gradio 화면입니다."""

from __future__ import annotations

import gradio as gr

from .styles import LUXURY_CSS, LUXURY_HEAD
from .tabs.packaging import build_packaging_tab
from .tabs.reels import build_reels_tab
from .tabs.sculpture import build_sculpture_tab
from .theme import build_luxury_theme

HEADER_HTML = """
<header class="maison-header">
  <h1 class="maison-wordmark">CUBEPOP</h1>
  <div class="maison-tagline">MAISON DE 3D &amp; PACKAGING ATELIER</div>
</header>
"""

FOOTER_HTML = """
<footer class="maison-footer">
  <div class="f-brand">CUBEPOP</div>
  <div class="f-meta">
    © 2026 MAISON CUBEPOP ATELIER &nbsp;·&nbsp; POWERED BY STABILITY AI
  </div>
</footer>
<div class="maison-ribbon">
  ATELIER CUBEPOP &nbsp;·&nbsp; PARIS — SEOUL &nbsp;·&nbsp; 3D SCULPTURE &amp; HAUTE PACKAGING STUDIO
</div>
"""


def create_app() -> gr.Blocks:
    """CubePop의 세 탭과 공통 헤더·푸터를 포함한 Gradio 앱을 구성합니다."""
    with gr.Blocks(
        title="CUBEPOP — Maison de 3D & Packaging",
        theme=build_luxury_theme(),
        css=LUXURY_CSS,
        head=LUXURY_HEAD,
        fill_width=True,
        delete_cache=(3600, 3600),
    ) as demo:
        gr.HTML(HEADER_HTML)

        with gr.Column(elem_classes=["maison-shell"]):
            with gr.Tabs(elem_classes=["maison-tabs"]):
                build_sculpture_tab()
                build_packaging_tab()
                build_reels_tab()

        gr.HTML(FOOTER_HTML)

    return demo
