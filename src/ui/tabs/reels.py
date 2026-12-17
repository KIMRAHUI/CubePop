"""탭 03 · 릴스 스튜디오 — 원본 자산, AI 배경과 한글 배너를 MP4로 구성합니다."""

from __future__ import annotations

from dataclasses import dataclass

import gradio as gr

from ... import config
from ...reels import REELS_BG_PRESETS
from ...viewers import build_empty_reels_stage_html
from ..components import (
    build_stepper_html,
    nav_row,
    primary_button,
    secondary_button,
    step_header,
    wire_wizard,
    wizard_step_body,
)
from ..handlers.reels import STAGE_HEIGHT, on_generate_reels
from ..presets import REELS_STEP_LABELS

TAB_ID = "tab_reels"


@dataclass
class ReelsTab:
    """다른 탭과 연결할 때 필요한 릴스 탭 컴포넌트 묶음입니다."""

    upload_file: gr.File


def build_reels_tab() -> ReelsTab:
    """원본 선택, 배경 설정과 릴스 생성 기능을 갖춘 탭을 구성합니다."""
    with gr.Tab("03 · REELS STUDIO", id=TAB_ID):
        with gr.Row(equal_height=False):
            with gr.Column(scale=5, elem_classes=["atelier-panel", "wizard-panel"]):
                stepper = gr.HTML(value=build_stepper_html(1, REELS_STEP_LABELS))

                # --- 1단계: 제품 또는 피규어 원본 ---
                with wizard_step_body(visible=True) as step1:
                    step_header(
                        "STEP 01 · PRODUCT / FIGURINE SOURCE",
                        "릴스 주인공 업로드",
                        "다운로드한 3D 모델(.GLB)이나 제품·피규어 이미지(.PNG · .JPG)를 직접 올려주세요.",
                    )
                    upload_file = gr.File(
                        label="3D 모델(.GLB) 또는 이미지(.PNG/.JPG) 업로드",
                        file_types=[".glb", ".gltf", ".png", ".jpg", ".jpeg", ".webp"],
                        type="filepath",
                        height=280,
                    )
                    with nav_row():
                        s1_next = primary_button("다음")

                # --- 2단계: 스튜디오 배경 ---
                with wizard_step_body(visible=False) as step2:
                    step_header("STEP 02 · STUDIO BACKDROP", "스튜디오 배경 연출")
                    bg_dd = gr.Dropdown(
                        label="스튜디오 무드 프리셋 (5종)",
                        choices=list(REELS_BG_PRESETS.keys()),
                        value="파리 대리석 부티크 (Parisian Marble)",
                    )
                    use_ai_cb = gr.Checkbox(
                        label="로컬 RTX AI 배경 생성 (SDXL-Turbo 4스텝 · 해제 시 1초 즉시 배경)",
                        value=not config.DEMO_MODE,
                        interactive=not config.DEMO_MODE,
                        visible=not config.DEMO_MODE,
                    )
                    if config.DEMO_MODE:
                        gr.HTML(
                            '<div class="maison-status">'
                            "<strong>웹 데모 배경 안내</strong> · CPU 데모 환경에서는 즉시 생성되는 에디토리얼 스튜디오 배경이 적용됩니다."
                            "</div>"
                        )
                    custom_bg_tb = gr.Textbox(
                        label="추가 배경 키워드 (선택 · 영문 권장)",
                        placeholder="예: floating gold dust, soft morning sunbeams, pastel ribbons",
                        lines=2,
                    )
                    dur_sl = gr.Slider(label="릴스 영상 길이 (초)", minimum=3.0, maximum=7.0, step=1.0, value=5.0)
                    with nav_row():
                        s2_prev = secondary_button("이전")
                        s2_next = primary_button("다음")

                # --- 3단계: 한글 배너와 MP4 영상 생성 ---
                with wizard_step_body(visible=False) as step3:
                    step_header("STEP 03 · KOREAN BANNER &amp; EXPORT", "한글 배너 &amp; 9:16 릴스 제작")
                    eyebrow_tb = gr.Textbox(label="상단 브랜드 태그", value="MAISON CUBEPOP · EDITION N°01")
                    head_tb = gr.Textbox(label="메인 한글 헤드라인", value="나만의 3D 아트토이 컬렉션")
                    sub_tb = gr.Textbox(label="서브 카피", value="사진 한 장으로 완성하는 프리미엄 3D 굿즈")
                    cta_tb = gr.Textbox(label="하단 CTA 버튼 문구", value="지금 바로 만나보세요")
                    gen_btn = primary_button("9:16 릴스 홍보영상(MP4) 만들기")
                    status_html = gr.HTML(value="")
                    with nav_row():
                        s3_prev = secondary_button("이전")
                        s3_home = secondary_button("처음으로")

            # 오른쪽 9:16 영상 미리보기 영역
            with gr.Column(scale=7, elem_classes=["stage-col"]):
                video_html = gr.HTML(value=build_empty_reels_stage_html(700))
                dl_btn = gr.DownloadButton(
                    label="DOWNLOAD 9:16 REELS .MP4",
                    visible=False,
                    variant="primary",
                    elem_classes=["maison-cta-primary"],
                )

    # ----------------------------------------------------------------------
    # 이벤트 연결
    # ----------------------------------------------------------------------
    wire_wizard(
        stepper,
        [step1, step2, step3],
        REELS_STEP_LABELS,
        [(s1_next, 2), (s2_prev, 1), (s2_next, 3), (s3_prev, 2), (s3_home, 1)],
    )
    gen_btn.click(
        fn=on_generate_reels,
        inputs=[upload_file, bg_dd, custom_bg_tb, use_ai_cb, eyebrow_tb, head_tb, sub_tb, cta_tb, dur_sl],
        outputs=[video_html, dl_btn, status_html],
    )

    return ReelsTab(upload_file=upload_file)
