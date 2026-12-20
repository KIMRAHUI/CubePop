"""탭 02 · 패키징 부티크 — 1단계 형태·규격, 2단계 디자인·패턴·컬러, 3단계 소재·연출로 구성합니다.

Three.js 목업에 전달하는 각 입력은 ``build_mockup_view``의 매개변수 이름으로
``controls``에 등록합니다. 따라서 입력 순서는 별도의 목록을 수동으로 관리하지 않고
핸들러의 시그니처에서 가져옵니다.
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass
from typing import Any

import gradio as gr

from ... import config
from ...packaging import list_demo_patterns
from ..components import (
    build_stepper_html,
    nav_row,
    primary_button,
    secondary_button,
    step_header,
    wire_wizard,
    wizard_step_body,
)
from ..handlers.packaging import (
    DEFAULT_MOCKUP_KWARGS,
    build_default_mockup_html,
    build_mockup_view,
    can_use_demo_ai_pattern,
    on_apply_demo_pattern,
    on_artwork_source_change,
    on_custom_spec_change,
    on_demo_modes_change,
    on_generate_ai_pattern,
    on_palette_change,
    on_remove_white_change,
    on_silhouette_change,
    preload_zerogpu_sdxl_turbo,
    refresh_mockup_if_no_alert,
)
from ..presets import (
    BAG_SPEC_PRESETS,
    BOX_CORNER_MAP,
    BOX_PRESETS_EXT,
    CAP_COLOR_MAP,
    CUP_LID_MAP,
    CUP_SPEC_PRESETS,
    FINISH_MAP,
    NOZZLE_STYLE_MAP,
    PERFUME_CAP_MAP,
    PERFUME_SHAPE_MAP,
    PERFUME_SPEC_PRESETS,
    PKG_STEP_LABELS,
    SILHOUETTE_MAP,
    SPRAY_SPEC_PRESETS,
    STUDIO_BACKDROPS,
    TIN_SHAPE_MAP,
    TIN_SPEC_PRESETS,
    UNIFIED_PALETTE_CHOICES,
)

TAB_ID = "tab_packaging"
MOCKUP_PARAMS = tuple(inspect.signature(build_mockup_view).parameters)

Controls = dict[str, Any]


@dataclass
class PackagingTab:
    """다른 탭과 연결할 때 필요한 패키징 탭 컴포넌트 묶음입니다."""

    mockup_img: gr.Image


# ---------------------------------------------------------------------------
# 1단계 · 패키지 선택 & 규격 (형태와 비율만 결정)
# ---------------------------------------------------------------------------
def _build_shape_groups(c: Controls) -> dict[str, Any]:
    """각 패키지 형태의 표준 규격과 외형 옵션을 만들고 표시 여부를 제어할 그룹을 반환합니다."""
    g: dict[str, Any] = {}

    with gr.Column(visible=False) as g["box"]:
        c["box_preset"] = gr.Dropdown(
            label="표준 박스 규격 (또는 직접 커스텀)",
            choices=list(BOX_PRESETS_EXT.keys()),
            value="화장품 단상자 · 세로형 (60×120×40mm)",
        )
        c["box_corner_label"] = gr.Dropdown(label="모서리 디자인", choices=list(BOX_CORNER_MAP.keys()), value="각진 모서리")
        with gr.Row(visible=False) as g["box_custom"]:
            c["box_w"] = gr.Slider(label="가로(W)", minimum=0.8, maximum=3.5, step=0.1, value=1.8)
            c["box_h"] = gr.Slider(label="세로(H)", minimum=0.8, maximum=3.5, step=0.1, value=2.4)
            c["box_d"] = gr.Slider(label="깊이(D)", minimum=0.5, maximum=3.0, step=0.1, value=1.0)

    with gr.Column(visible=True) as g["perfume"]:
        c["perfume_spec"] = gr.Dropdown(
            label="표준 용량 · 규격 (또는 직접 커스텀)",
            choices=list(PERFUME_SPEC_PRESETS.keys()),
            value="50ml 스탠다드 (58×100mm)",
        )
        with gr.Row():
            c["perfume_shape_label"] = gr.Dropdown(
                label="향수병 실루엣", choices=list(PERFUME_SHAPE_MAP.keys()), value="사각 유리 보틀"
            )
            c["perfume_cap_label"] = gr.Dropdown(
                label="향수 캡 디자인", choices=list(PERFUME_CAP_MAP.keys()), value="스퀘어 메탈 캡"
            )

    with gr.Column(visible=False) as g["spray"]:
        c["spray_spec"] = gr.Dropdown(
            label="표준 용량 · 규격 (또는 직접 커스텀)",
            choices=list(SPRAY_SPEC_PRESETS.keys()),
            value="100ml 페이셜 미스트 (Ø42×145mm)",
        )
        c["nozzle_label"] = gr.Dropdown(label="분사구 디자인", choices=list(NOZZLE_STYLE_MAP.keys()), value="캡형 미스트 스프레이")
        c["show_cap"] = gr.Checkbox(label="투명 보호 캡 (캡형 미스트용)", value=True)

    # 향수병과 스프레이가 공유하는 커스텀 크기 슬라이더입니다.
    with gr.Column(visible=True) as g["bottle_dims"]:
        with gr.Row(visible=False) as g["bottle_custom"]:
            c["bottle_radius"] = gr.Slider(label="용기 폭", minimum=0.45, maximum=1.10, step=0.03, value=0.76)
            c["bottle_height"] = gr.Slider(label="용기 높이", minimum=1.35, maximum=3.20, step=0.05, value=2.15)

    with gr.Column(visible=False) as g["tin"]:
        c["tin_spec"] = gr.Dropdown(
            label="표준 틴케이스 규격 (또는 직접 커스텀)",
            choices=list(TIN_SPEC_PRESETS.keys()),
            value="스탠다드 쿠키 틴 (Ø150×65mm)",
        )
        c["tin_shape_label"] = gr.Dropdown(label="틴케이스 형태", choices=list(TIN_SHAPE_MAP.keys()), value="원형 틴케이스")
        with gr.Row(visible=False) as g["tin_custom"]:
            c["tin_radius"] = gr.Slider(label="폭(반지름)", minimum=0.75, maximum=1.75, step=0.05, value=1.25)
            c["tin_height"] = gr.Slider(label="높이", minimum=0.45, maximum=1.65, step=0.05, value=0.85)

    with gr.Column(visible=False) as g["cup"]:
        c["cup_spec"] = gr.Dropdown(
            label="표준 컵 용량 · 규격 (또는 직접 커스텀)",
            choices=list(CUP_SPEC_PRESETS.keys()),
            value="12oz 톨 · 360ml (Ø88×112mm)",
        )
        c["cup_lid_label"] = gr.Dropdown(label="뚜껑 디자인", choices=list(CUP_LID_MAP.keys()), value="플랫 리드")
        with gr.Row(visible=False) as g["cup_custom"]:
            c["cup_radius"] = gr.Slider(label="컵 입구 폭", minimum=0.55, maximum=1.05, step=0.03, value=0.76)
            c["cup_height"] = gr.Slider(label="컵 높이", minimum=1.35, maximum=2.95, step=0.05, value=2.15)

    with gr.Column(visible=False) as g["bag"]:
        c["bag_spec"] = gr.Dropdown(
            label="표준 쇼핑백 규격 (또는 직접 커스텀)",
            choices=list(BAG_SPEC_PRESETS.keys()),
            value="M · 부티크 스탠다드 (250×280×110mm)",
        )
        with gr.Row(visible=False) as g["bag_custom"]:
            c["bag_w"] = gr.Slider(label="가로(W)", minimum=1.2, maximum=3.2, step=0.1, value=2.1)
            c["bag_h"] = gr.Slider(label="세로(H)", minimum=1.4, maximum=3.2, step=0.1, value=2.4)
            c["bag_d"] = gr.Slider(label="깊이(D)", minimum=0.5, maximum=1.6, step=0.05, value=0.92)

    return g


def _build_step1(c: Controls) -> tuple[dict[str, Any], gr.Button]:
    """패키지 종류와 표준 규격·외형 디테일을 고르는 첫 번째 단계를 구성합니다."""
    step_header(
        "STEP 01 · SILHOUETTE &amp; SPEC",
        "패키지 선택 &amp; 규격",
        "원하는 패키지 형태와 표준 용량·규격, 캡·모서리·분사구 등 외형을 먼저 선택하세요.",
    )
    c["product_choice"] = gr.Dropdown(label="패키지 종류 (6종)", choices=list(SILHOUETTE_MAP.keys()), value="향수 보틀")
    groups = _build_shape_groups(c)
    with nav_row():
        next_btn = primary_button("다음")
    return groups, next_btn


# ---------------------------------------------------------------------------
# 2단계 · 디자인 · 패턴 · 컬러 (아트워크, AI 패턴·그림, 본체 컬러 통합)
# ---------------------------------------------------------------------------
def _build_step2(c: Controls) -> tuple[gr.Button, gr.Button, dict[str, Any]]:
    """직접 업로드·AI 패턴/그림 생성·본체 컬러와 아트워크 배치를 한곳에서 설정합니다."""
    step_header(
        "STEP 02 · ARTWORK, PATTERN &amp; COLOR",
        "디자인 · 패턴 · 컬러",
        "직접 로고를 올리거나 AI로 반복 패턴·한 장 그림을 생성하고, 본체 컬러와 배치를 조절하세요.",
    )
    # 중복 업로드 UI를 없애고 AI 반복 패턴·한 장 그림 경로를 내부 상태로 깔끔하게 관리합니다.
    c["pattern_img_path"] = gr.State(None)
    c["single_art_img_path"] = gr.State(None)

    ai_ui: dict[str, Any] = {}
    ai_ui["source"] = gr.Radio(
        label="아트워크 방식",
        choices=["직접 업로드", "AI 패턴 · 그림 생성"],
        value="직접 업로드",
    )

    with gr.Column(visible=True) as ai_ui["upload_group"]:
        c["mockup_img_path"] = gr.Image(label="라벨 · 로고 아트워크 (선택)", type="filepath", height=180)
        with gr.Row():
            c["remove_white"] = gr.Checkbox(label="흰색 배경 투명화 (스티커 효과)", value=False)
            c["white_thresh"] = gr.Slider(
                label="배경 제거 민감도", minimum=200, maximum=252, step=1, value=238, visible=False
            )

    with gr.Column(visible=False) as ai_ui["ai_group"]:
        # ZeroGPU 환경에서는 앱 시작 시점(GPU 함수 밖)에 SDXL-Turbo를 미리 로드해 30초 시간 초과를 방지합니다.
        preload_zerogpu_sdxl_turbo()
        allow_prompt_gen = can_use_demo_ai_pattern()
        if allow_prompt_gen:
            if config.DEMO_MODE:
                gr.HTML(
                    '<div class="maison-status">'
                    "<strong>ZeroGPU 직접 생성</strong> · 처음 생성은 1~2분 걸릴 수 있어요. "
                    "(최대 100자 · 세션당 10분 5회 · 하루 무료 할당량 제한)"
                    "</div>"
                )
            ai_ui["prompt"] = gr.Textbox(
                label="패턴 · 그림 설명 (최대 100자)",
                placeholder="예: 빈티지 그린 바탕에 골드 별무늬와 리본 크리스마스 패턴",
                lines=2,
            )
            ai_ui["modes"] = gr.CheckboxGroup(
                label="생성 · 적용 모드 (복수 선택 가능)",
                choices=["반복 패턴", "한 장 그림"],
                value=["반복 패턴"],
            )
            ai_ui["gen_btn"] = primary_button("AI 패턴 · 그림 생성")

        if config.DEMO_MODE:
            demo_items = list_demo_patterns()
            tile_choices = [item.label for item in demo_items if item.mode == "tile"]
            single_choices = [item.label for item in demo_items if item.mode == "single"]

            def _build_demo_picker():
                if not allow_prompt_gen:
                    gr.HTML(
                        '<div class="maison-status">'
                        "<strong>웹 데모 안내</strong> · 미리 생성된 오리지널 AI 패턴·그림 예시를 선택해 적용하고 PNG로 다운로드할 수 있습니다."
                        "</div>"
                    )
                    ai_ui["modes"] = gr.CheckboxGroup(
                        label="적용 모드 (복수 선택 가능)",
                        choices=["반복 패턴", "한 장 그림"],
                        value=["반복 패턴"],
                    )
                ai_ui["demo_tile_dd"] = gr.Dropdown(
                    label="반복 패턴 예시",
                    choices=tile_choices,
                    value=tile_choices[0] if tile_choices else None,
                    visible=True,
                )
                ai_ui["demo_single_dd"] = gr.Dropdown(
                    label="한 장 그림 예시",
                    choices=single_choices,
                    value=single_choices[0] if single_choices else None,
                    visible=False,
                )
                ai_ui["demo_btn"] = primary_button("예시 패턴 · 그림 적용")

            if allow_prompt_gen:
                with gr.Accordion("또는 미리 만든 예시 패턴 · 그림 적용", open=False):
                    _build_demo_picker()
            else:
                _build_demo_picker()

        with gr.Row():
            ai_ui["tile_preview"] = gr.Image(
                label="반복 패턴 미리보기", type="filepath", interactive=False, height=120, visible=False
            )
            ai_ui["single_preview"] = gr.Image(
                label="한 장 그림 미리보기", type="filepath", interactive=False, height=120, visible=False
            )
        with gr.Row():
            ai_ui["tile_dl"] = gr.DownloadButton(
                label="반복 패턴 (.PNG) 다운로드", visible=False, elem_classes=["maison-secondary-btn"]
            )
            ai_ui["single_dl"] = gr.DownloadButton(
                label="한 장 그림 (.PNG) 다운로드", visible=False, elem_classes=["maison-secondary-btn"]
            )

    c["palette_name"] = gr.Dropdown(label="본체 컬러 / 기본 패턴", choices=UNIFIED_PALETTE_CHOICES, value="포슬린 아이보리")
    with gr.Row():
        c["custom_color"] = gr.ColorPicker(label="직접 색상 선택", value="#FAF8F5", visible=False)
        c["pattern_repeat"] = gr.Slider(label="패턴 밀도", minimum=1, maximum=8, step=1, value=3, visible=False)
    with gr.Row():
        c["img_scale"] = gr.Slider(label="아트워크 크기", minimum=0.3, maximum=1.2, step=0.02, value=0.86)
        c["img_offset_y"] = gr.Slider(label="상하 위치", minimum=-1.0, maximum=1.0, step=0.05, value=0.0)

    with nav_row():
        prev_btn = secondary_button("이전")
        next_btn = primary_button("다음")
    return prev_btn, next_btn, ai_ui


# ---------------------------------------------------------------------------
# 3단계 · 소재 · 배경 & 마무리 연출
# ---------------------------------------------------------------------------
def _build_step3(c: Controls, g: dict[str, Any]) -> tuple[gr.Button, gr.Button]:
    """표면 질감, 캡 컬러, 스튜디오 배경 및 형태별 라벨 마무리 옵션을 설정합니다."""
    step_header(
        "STEP 03 · FINISH &amp; STAGING",
        "소재 · 배경 · 마무리",
        "패키지 표면 질감과 캡 컬러, 스튜디오 배경을 고르고 라벨 마감 디테일을 정리하세요.",
    )
    with gr.Row():
        c["finish_label"] = gr.Dropdown(label="표면 질감", choices=list(FINISH_MAP.keys()), value="새틴 실크")
        c["cap_label"] = gr.Dropdown(label="캡 · 손잡이 컬러", choices=list(CAP_COLOR_MAP.keys()), value="샴페인 골드")
    with gr.Row():
        c["backdrop_name"] = gr.Dropdown(label="스튜디오 배경", choices=list(STUDIO_BACKDROPS.keys()), value="갤러리 아이보리")
        c["auto_rotate"] = gr.Checkbox(label="360° 자동 회전", value=True)

    # 2단계 흰색 배경 투명화와 자동 연동(중복 체크박스 제거)
    c["label_transparent"] = gr.State(False)

    with gr.Column(visible=False) as g["box_finish"]:
        c["apply_all_sides"] = gr.Checkbox(label="박스 뒷면 · 옆면에도 디자인 반복", value=False)

    with gr.Column(visible=True) as g["bottle_finish"]:
        with gr.Row():
            c["label_wrap_deg"] = gr.Slider(label="라벨 감싸기(°)", minimum=90, maximum=360, step=10, value=190)
            c["label_height_ratio"] = gr.Slider(label="라벨 높이", minimum=0.35, maximum=0.92, step=0.02, value=0.70)

    with nav_row():
        prev_btn = secondary_button("이전")
        home_btn = secondary_button("처음으로")
    return prev_btn, home_btn


# ---------------------------------------------------------------------------
# 탭 구성
# ---------------------------------------------------------------------------
def _wire_visibility(c: Controls, g: dict[str, Any], last_base_palette: gr.State) -> None:
    """선택한 패키지와 프리셋에 따라 관련 조절 항목의 표시 상태를 연결합니다."""
    c["product_choice"].change(
        fn=on_silhouette_change,
        inputs=[c["product_choice"]],
        outputs=[
            g["box"],
            g["perfume"],
            g["spray"],
            g["bottle_dims"],
            g["tin"],
            g["cup"],
            g["bag"],
            g["box_finish"],
            g["bottle_finish"],
        ],
    )
    for spec_key, row_key in (
        ("box_preset", "box_custom"),
        ("perfume_spec", "bottle_custom"),
        ("spray_spec", "bottle_custom"),
        ("tin_spec", "tin_custom"),
        ("cup_spec", "cup_custom"),
        ("bag_spec", "bag_custom"),
    ):
        c[spec_key].change(fn=on_custom_spec_change, inputs=[c[spec_key]], outputs=[g[row_key]])

    c["palette_name"].change(
        fn=on_palette_change,
        inputs=[c["palette_name"], last_base_palette],
        outputs=[c["custom_color"], c["pattern_repeat"], last_base_palette],
    )
    c["remove_white"].change(
        fn=on_remove_white_change,
        inputs=[c["remove_white"]],
        outputs=[c["white_thresh"], c["label_transparent"]],
    )


def build_packaging_tab() -> PackagingTab:
    """패키지 목업 설정과 실시간 미리보기를 포함하는 탭을 구성합니다."""
    controls: Controls = {}

    with gr.Tab("02 · PACKAGING BOUTIQUE", id=TAB_ID):
        with gr.Row(equal_height=False):
            with gr.Column(scale=5, elem_classes=["atelier-panel", "wizard-panel"]):
                stepper = gr.HTML(value=build_stepper_html(1, PKG_STEP_LABELS))
                with wizard_step_body(visible=True) as step1:
                    groups, s1_next = _build_step1(controls)
                with wizard_step_body(visible=False) as step2:
                    s2_prev, s2_next, ai_ui = _build_step2(controls)
                with wizard_step_body(visible=False) as step3:
                    s3_prev, s3_home = _build_step3(controls, groups)

            # 오른쪽 실시간 3D 패키지 미리보기
            with gr.Column(scale=7, elem_classes=["stage-col"]):
                mockup_viewer = gr.HTML(value=build_default_mockup_html())
        alert_modal = gr.HTML(value="")
        last_base_palette = gr.State("포슬린 아이보리")
        rate_state = gr.State([])

    missing = set(MOCKUP_PARAMS) - controls.keys()
    assert not missing, f"Packaging controls missing for: {sorted(missing)}"
    assert set(MOCKUP_PARAMS) == set(DEFAULT_MOCKUP_KWARGS), "DEFAULT_MOCKUP_KWARGS out of sync"

    wire_wizard(
        stepper,
        [step1, step2, step3],
        PKG_STEP_LABELS,
        [(s1_next, 2), (s2_prev, 1), (s2_next, 3), (s3_prev, 2), (s3_home, 1)],
    )
    _wire_visibility(controls, groups, last_base_palette)

    mockup_inputs = [controls[name] for name in MOCKUP_PARAMS]
    # 사용자 직접 조작(.input / 이미지 .upload·.clear)에만 반응시켜 AI 생성 후 중복 렌더링(2회)을 방지합니다.
    user_triggers = []
    for ctrl in mockup_inputs:
        if isinstance(ctrl, gr.State):
            continue
        if isinstance(ctrl, gr.Image):
            user_triggers.extend([ctrl.upload, ctrl.clear])
        elif hasattr(ctrl, "input"):
            user_triggers.append(ctrl.input)
        else:
            user_triggers.append(ctrl.change)
    gr.on(triggers=user_triggers, fn=build_mockup_view, inputs=mockup_inputs, outputs=[mockup_viewer])

    ai_ui["source"].change(
        fn=on_artwork_source_change,
        inputs=[ai_ui["source"]],
        outputs=[ai_ui["upload_group"], ai_ui["ai_group"]],
    )

    ai_outputs = [
        controls["palette_name"],
        controls["pattern_img_path"],
        controls["single_art_img_path"],
        ai_ui["tile_preview"],
        ai_ui["single_preview"],
        ai_ui["tile_dl"],
        ai_ui["single_dl"],
    ]
    if "gen_btn" in ai_ui:
        # mockup_viewer를 outputs에 포함해 AI 생성 중 오른쪽 프리뷰에 마름모 파동 로딩을 표시합니다.
        ai_ui["gen_btn"].click(
            fn=on_generate_ai_pattern,
            inputs=[ai_ui["prompt"], ai_ui["modes"], controls["palette_name"], last_base_palette, rate_state],
            outputs=ai_outputs + [mockup_viewer, alert_modal, rate_state],
            concurrency_limit=1,
        ).then(
            fn=refresh_mockup_if_no_alert,
            inputs=[alert_modal] + mockup_inputs,
            outputs=[mockup_viewer],
        )
    if "demo_btn" in ai_ui:
        ai_ui["modes"].change(
            fn=on_demo_modes_change,
            inputs=[ai_ui["modes"]],
            outputs=[ai_ui["demo_tile_dd"], ai_ui["demo_single_dd"]],
        )
        ai_ui["demo_btn"].click(
            fn=on_apply_demo_pattern,
            inputs=[
                ai_ui["modes"],
                ai_ui["demo_tile_dd"],
                ai_ui["demo_single_dd"],
                controls["palette_name"],
                last_base_palette,
            ],
            outputs=ai_outputs,
        ).then(fn=build_mockup_view, inputs=mockup_inputs, outputs=[mockup_viewer])

    return PackagingTab(mockup_img=controls["mockup_img_path"])
