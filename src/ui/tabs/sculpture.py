"""탭 01 · 3D 조형 스튜디오 — 프롬프트 안내, 이미지 업로드와 모델 마감을 제공합니다."""

from __future__ import annotations

from dataclasses import dataclass

import gradio as gr

from ... import config
from ...viewers import build_empty_sculpture_stage_html
from ..components import (
    build_stepper_html,
    nav_row,
    primary_button,
    secondary_button,
    step_header,
    wire_wizard,
    wizard_step_body,
)
from ..examples import list_example_assets
from ..handlers.sculpture import (
    STAGE_HEIGHT,
    on_generate_3d,
    on_open_pointcloud_editor,
    on_regenerate_from_pointcloud,
    on_select_example,
    render_sculpture_stage,
)
from ..presets import (
    DEFAULT_AO_SHADING,
    DEFAULT_CHROMA_SCALE,
    DEFAULT_EXPOSURE,
    DEFAULT_TONE_MAPPING,
    ENGINE_MAP,
    QUALITY_MAP,
    SCULPTURE_FINISH_MAP,
    SCULPTURE_STEP_LABELS,
    STUDIO_BACKDROPS,
    TONE_MAPPING_MAP,
)

TAB_ID = "tab_sculpture"

PROMPT_EN = (
    "A cute original collectible vinyl art toy figurine of [오리지널 캐릭터/브랜드 마스코트, 예: cream Shiba Inu mascot], "
    "original character design (no copyrighted or famous IP characters), "
    "Pop Mart / Be@rbrick style, full body standing upright, front-facing straight-on view, "
    "simple compact rounded silhouette, chunky 3D proportions, smooth closed body, "
    "NO tail, NO wings, NO cape, NO long hair, NO back accessories, NO thin limbs, "
    "NO overlapping arms, NO floating or fragile parts, "
    "soft matte satin PVC material, even soft studio lighting, "
    "pure solid white background, single standalone object, centered, no text, no shadows, 3D product photo"
)
PROMPT_KO = (
    "[오리지널 캐릭터/브랜드 마스코트, 예: 크림색 시바견 마스코트] 모티브의 창작 PVC 아트토이 피규어, "
    "저작권 없는 오리지널 디자인(기존 유명 캐릭터 제외), 팝마트·베어브릭 스타일, "
    "정면 수평 구도로 똑바로 선 전신, 둥글고 단순한 컴팩트 실루엣, 통통한 3D 비율, "
    "꼬리·날개·망토·긴 머리카락·등 뒤 장식·얇은 팔다리·겹치는 소품 없음, "
    "부드러운 무광 새틴 PVC 질감, 순백색 배경, 균일한 스튜디오 조명, 중앙 단일 오브제, 텍스트·그림자 없음"
)


@dataclass
class SculptureTab:
    """다른 탭이나 콜백에서 참조하는 조형 탭의 구성 요소입니다."""

    char_img: gr.Image


def build_sculpture_tab() -> SculptureTab:
    """이미지 업로드, 3D 생성과 모델 마감 기능을 갖춘 탭을 구성합니다."""
    with gr.Tab("01 · 3D SCULPTURE ATELIER", id=TAB_ID):
        st_raw_glb = gr.State(None)
        st_glb_name = gr.State("cubepop_sculpture")
        st_palette = gr.State(None)  # 입력 사진의 색상 팔레트(Lab), 색상 보정에 사용
        st_pointcloud = gr.State(None)  # SPAR3D가 생성한 (N, 6) 형식의 점 구름
        st_src_bytes = gr.State(None)  # 점 구름으로 모델을 다시 만들 때 사용할 원본 이미지 데이터

        with gr.Row(equal_height=False):
            # 왼쪽 조작 영역: 높이가 고정된 3단계 위저드
            with gr.Column(scale=5, elem_classes=["atelier-panel", "wizard-panel"]):
                demo_mode = config.DEMO_MODE
                allow_cpu_gen = config.DEMO_ALLOW_CPU_GEN
                step_labels = (
                    ["01 · 예시 갤러리", "02 · 프롬프트", "03 · 질감 & 조명"]
                    if demo_mode
                    else SCULPTURE_STEP_LABELS
                )
                stepper = gr.HTML(value=build_stepper_html(1, step_labels))
                example_gallery = None

                # --- 1단계: 프롬프트(로컬) 또는 예시 갤러리(데모) ---
                with wizard_step_body(visible=True) as step1:
                    if demo_mode:
                        step_header(
                            "STEP 01 · DEMO EXAMPLE GALLERY",
                            "3D 예시 갤러리",
                            "썸네일을 클릭하면 미리 생성된 3D 피규어를 바로 돌려보고 질감·조명·다운로드를 체험할 수 있습니다.",
                        )
                        example_assets = list_example_assets()
                        if example_assets:
                            example_gallery = gr.Gallery(
                                label="예시 3D 모델 (클릭하여 열기)",
                                value=[(str(a.thumb_path), a.label) for a in example_assets],
                                columns=2,
                                rows=2,
                                height=320,
                                object_fit="contain",
                                allow_preview=False,
                            )
                        else:
                            gr.HTML(
                                '<div class="maison-status">'
                                "<strong>예시 준비 중</strong> · <code>examples/</code> 폴더에 <code>.glb</code>와 같은 이름의 "
                                "<code>.png</code> 썸네일을 넣으면 이곳에 갤러리가 표시됩니다."
                                "</div>"
                            )
                        with nav_row():
                            s1_next = primary_button("다음")
                    else:
                        step_header(
                            "STEP 01 · PREPARE ART-TOY IMAGE",
                            "아트토이 이미지 준비",
                            "<strong>꼬리·날개·망토 없는 둥글고 단순한 정면 구도</strong>의 아트토이 사진이 가장 깔끔하게 복원됩니다.<br/>\n"
                            "      아래 프롬프트를 복사해 <strong>Gemini · ChatGPT</strong>에서 만들어 보세요.",
                        )
                        gr.Textbox(
                            label="영문 프롬프트 (추천 · 우측 복사 아이콘 클릭)",
                            value=PROMPT_EN,
                            lines=4,
                            max_lines=4,
                            interactive=False,
                            show_copy_button=True,
                            elem_classes=["prompt-box"],
                        )
                        gr.Textbox(
                            label="한글 프롬프트 (Gemini 한글 입력용)",
                            value=PROMPT_KO,
                            lines=3,
                            max_lines=3,
                            interactive=False,
                            show_copy_button=True,
                            elem_classes=["prompt-box"],
                        )
                        with nav_row():
                            s1_next = primary_button("다음")

                # --- 2단계: 이미지 업로드와 3D 생성 (데모에서는 프롬프트 또는 선택적 CPU 생성) ---
                with wizard_step_body(visible=False) as step2:
                    if demo_mode and not allow_cpu_gen:
                        step_header(
                            "STEP 02 · ART-TOY PROMPT GUIDE",
                            "로컬 생성용 프롬프트",
                            "로컬 RTX GPU에서 3초 만에 3D를 생성할 때 사용하는 권장 프롬프트입니다.",
                        )
                        gr.Textbox(
                            label="영문 프롬프트 (추천 · 우측 복사 아이콘 클릭)",
                            value=PROMPT_EN,
                            lines=4,
                            max_lines=4,
                            interactive=False,
                            show_copy_button=True,
                            elem_classes=["prompt-box"],
                        )
                        gr.Textbox(
                            label="한글 프롬프트 (Gemini 한글 입력용)",
                            value=PROMPT_KO,
                            lines=3,
                            max_lines=3,
                            interactive=False,
                            show_copy_button=True,
                            elem_classes=["prompt-box"],
                        )
                        char_img = gr.Image(type="filepath", visible=False)
                        engine_radio = gr.State(next(iter(ENGINE_MAP)))
                        quality_radio = gr.State("고화질 (추천 · 1K 텍스처)")
                        generate_btn = gr.Button("3D 피규어 만들기", visible=False)
                        status_html = gr.HTML(value="")
                        with nav_row():
                            s2_prev = secondary_button("이전")
                            s2_next = secondary_button("다음")
                    else:
                        step_header("STEP 02 · UPLOAD &amp; 3D SCULPTING", "이미지 업로드 &amp; 3D 생성")
                        if demo_mode and allow_cpu_gen:
                            gr.HTML(
                                '<div class="maison-status">'
                                "<strong>CPU 생성 안내</strong> · 무료 CPU 환경에서는 3D 생성에 수 분이 걸릴 수 있습니다."
                                "</div>"
                            )
                        char_img = gr.Image(
                            label="ART-TOY / FIGURINE UPLOAD (PNG / JPG / WEBP)",
                            type="filepath",
                            height=255,
                        )
                        engine_radio = gr.State(next(iter(ENGINE_MAP)))
                        quality_radio = gr.Radio(
                            label="생성 화질",
                            choices=list(QUALITY_MAP.keys()),
                            value="고화질 (추천 · 1K 텍스처)",
                        )
                        generate_btn = primary_button("3D 피규어 만들기")
                        status_html = gr.HTML(value="")
                        with nav_row():
                            s2_prev = secondary_button("이전")
                            s2_next = secondary_button("다음")

                # --- 3단계: 표면 마감과 받침대 설정 ---
                with wizard_step_body(visible=False) as step3:
                    step_header(
                        "STEP 03 · STUDIO FINISH &amp; DISPLAY",
                        "표면 질감 &amp; 스튜디오 마감",
                        "완성된 3D 피규어의 PVC 질감, 스탠드 받침대, 조명과 배경을 실시간으로 조절하세요.",
                    )
                    surface_finish_dd = gr.Dropdown(
                        label="표면 질감",
                        choices=list(SCULPTURE_FINISH_MAP.keys()),
                        value="아트토이 PVC (피규어 추천 · 입체 광택)",
                    )
                    glb_bg_dd = gr.Dropdown(
                        label="스튜디오 배경",
                        choices=list(STUDIO_BACKDROPS.keys()),
                        value="갤러리 아이보리",
                    )
                    tone_mapping_dd = gr.Dropdown(
                        label="색감 모드",
                        choices=list(TONE_MAPPING_MAP.keys()),
                        value=DEFAULT_TONE_MAPPING,
                    )
                    exposure_sl = gr.Slider(
                        label="조명 밝기",
                        minimum=0.65,
                        maximum=1.5,
                        step=0.05,
                        value=DEFAULT_EXPOSURE,
                    )
                    chroma_sl = gr.Slider(
                        label="채도 (색감 차분하게 조절)",
                        minimum=0.70,
                        maximum=1.00,
                        step=0.02,
                        value=DEFAULT_CHROMA_SCALE,
                    )
                    shadow_lift_sl = gr.Slider(label="어두운 면 밝기 보정", minimum=0.0, maximum=1.0, step=0.05, value=0.0)
                    with gr.Row():
                        add_base_cb = gr.Checkbox(label="피규어 스탠드 받침대", value=True)
                        glb_rot_cb = gr.Checkbox(label="360° 자동 회전", value=True)
                    with gr.Row():
                        ao_shading_cb = gr.Checkbox(label="입체 그늘 (오목부 음영)", value=DEFAULT_AO_SHADING)
                        backside_cb = gr.Checkbox(label="뒷면 탁한 색 보정", value=True)
                    color_snap_cb = gr.Checkbox(label="입력 사진 색상으로 정리 (색 틀어짐 · 얼룩 노이즈 제거)", value=True)
                    with nav_row():
                        s3_prev = secondary_button("이전")
                        s3_home = secondary_button("처음으로")

            # 오른쪽 갤러리 미리보기 영역
            with gr.Column(scale=7, elem_classes=["stage-col"]):
                sculpture_viewer = gr.HTML(value=build_empty_sculpture_stage_html(700))
                with gr.Row():
                    download_glb_btn = gr.DownloadButton(
                        label="DOWNLOAD 3D .GLB",
                        visible=False,
                        variant="primary",
                        elem_classes=["maison-cta-primary"],
                    )
                    edit_pc_btn = gr.Button(
                        "점 구름 편집",
                        visible=False,
                        variant="secondary",
                        elem_classes=["maison-cta-secondary"],
                    )

                # Three.js 점 구름 편집기 iframe에서 Gradio 콜백으로 전달하는 숨김 DOM 연결 요소
                pc_keep_input = gr.Textbox(
                    value="",
                    elem_id="cubepop-pc-keep-input",
                    elem_classes=["pc-bridge-hidden"],
                    show_label=False,
                )
                pc_regen_btn = gr.Button(
                    "REGEN_PC",
                    elem_id="cubepop-pc-regen-btn",
                    elem_classes=["pc-bridge-hidden"],
                )
                pc_cancel_btn = gr.Button(
                    "CANCEL_PC",
                    elem_id="cubepop-pc-cancel-btn",
                    elem_classes=["pc-bridge-hidden"],
                )

    # ----------------------------------------------------------------------
    # 이벤트 연결
    # ----------------------------------------------------------------------
    wire_wizard(
        stepper,
        [step1, step2, step3],
        step_labels,
        [
            (s1_next, 2),
            (s2_prev, 1),
            (s2_next, 3),
            (s3_prev, 2),
            (s3_home, 1),
        ],
    )

    finish_controls = [
        shadow_lift_sl,
        surface_finish_dd,
        exposure_sl,
        glb_rot_cb,
        glb_bg_dd,
        add_base_cb,
        backside_cb,
        color_snap_cb,
        tone_mapping_dd,
        chroma_sl,
        ao_shading_cb,
    ]

    if example_gallery is not None:
        example_gallery.select(
            fn=on_select_example,
            inputs=finish_controls,
            outputs=[st_raw_glb, st_glb_name, st_palette, sculpture_viewer, download_glb_btn, status_html],
        )

    generate_btn.click(
        fn=on_generate_3d,
        inputs=[char_img, engine_radio, quality_radio, *finish_controls],
        outputs=[
            st_raw_glb,
            st_glb_name,
            st_palette,
            st_pointcloud,
            st_src_bytes,
            sculpture_viewer,
            download_glb_btn,
            edit_pc_btn,
            status_html,
        ],
    )

    edit_pc_btn.click(
        fn=on_open_pointcloud_editor,
        inputs=[st_pointcloud, glb_bg_dd],
        outputs=[sculpture_viewer, status_html],
    )

    pc_regen_btn.click(
        fn=on_regenerate_from_pointcloud,
        inputs=[pc_keep_input, st_src_bytes, st_pointcloud, st_glb_name, st_palette, quality_radio, *finish_controls],
        outputs=[st_raw_glb, st_pointcloud, sculpture_viewer, download_glb_btn, status_html],
    )

    # GPU 연산 없이 표면과 조명 설정을 즉시 반영합니다.
    polish_inputs = [st_raw_glb, st_glb_name, st_palette, *finish_controls]
    pc_cancel_btn.click(
        fn=render_sculpture_stage,
        inputs=polish_inputs,
        outputs=[sculpture_viewer, download_glb_btn],
    )
    for ctrl in finish_controls:
        ctrl.change(
            fn=render_sculpture_stage,
            inputs=polish_inputs,
            outputs=[sculpture_viewer, download_glb_btn],
        )

    return SculptureTab(char_img=char_img)
