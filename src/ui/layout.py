"""헤더, 세 개 탭, 푸터와 탭 간 연동을 포함하는 최상위 Gradio 화면입니다."""

from __future__ import annotations

import gradio as gr

from .. import config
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

DEMO_MODAL_HTML = """
<div id="cubepop-demo-modal" class="maison-modal-backdrop" role="dialog" aria-modal="true" aria-label="웹 데모 안내"
     onclick="if(event.target===this){this.style.display='none';}">
  <div class="maison-modal-card">
    <div class="maison-modal-emblem"><span></span></div>
    <div class="maison-modal-eyebrow">MAISON CUBEPOP · WEB DEMO EDITION</div>
    <h2 class="maison-modal-title">웹 데모 아틀리에 안내</h2>
    <p class="maison-modal-body">
      실제 <strong>이미지 → 3D 피규어 생성</strong>은<br/>
      로컬 RTX GPU에서 약 3초 만에 실행됩니다.<br/><br/>
      이 웹 데모에서는 <strong>예시 3D 갤러리</strong>와<br/>
      <strong>6종 패키지 3D 목업</strong>, <strong>9:16 릴스 제작</strong>을<br/>
      바로 체험해 보실 수 있습니다.
    </p>
    <button type="button" class="maison-modal-btn" id="cubepop-demo-modal-close"
            onclick="var m=document.getElementById('cubepop-demo-modal');if(m)m.style.display='none';">
      아틀리에 시작하기
    </button>
  </div>
</div>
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
        if config.DEMO_MODE:
            gr.HTML(DEMO_MODAL_HTML)

        with gr.Column(elem_classes=["maison-shell"]):
            with gr.Tabs(elem_classes=["maison-tabs"]):
                build_sculpture_tab()
                build_packaging_tab()
                build_reels_tab()

        gr.HTML(FOOTER_HTML)

    return demo
