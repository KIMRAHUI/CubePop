"""탭 02 · 패키징 부티크 — 형태와 아트워크, 색상·마감, 세부 형상을 설정합니다.

Three.js 목업에 전달하는 각 입력은 ``build_mockup_view``의 매개변수 이름으로
``controls``에 등록합니다. 따라서 입력 순서는 별도의 목록을 수동으로 관리하지 않고
핸들러의 시그니처에서 가져옵니다.
"""

from __future__ import annotations

import inspect
from dataclasses import dataclass
from typing import Any

import gradio as gr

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
    on_custom_spec_change,
    on_palette_change,
    on_remove_white_change,
    on_silhouette_change,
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
# 1단계 · 패키지 형태와 아트워크
# ---------------------------------------------------------------------------
def _build_step1(c: Controls) -> gr.Button:
    """패키지 형태와 라벨 아트워크를 선택하는 첫 번째 단계를 구성합니다."""
    step_header(
        "STEP 01 · SILHOUETTE &amp; ARTWORK",
        "패키지 선택 &amp; 아트워크",
        "향수·스프레이, 제품 박스, 쿠키 틴케이스, 카페 종이컵, 쇼핑백 중 원하는 패키지를 고르고 로고·캐릭터를 올려보세요.",
    )
    c["product_choice"] = gr.Dropdown(label="패키지 종류 (6종)", choices=list(SILHOUETTE_MAP.keys()), value="향수 보틀")
    c["mockup_img_path"] = gr.Image(label="라벨 · 로고 아트워크 (선택)", type="filepath", height=220)
    with gr.Row():
        c["remove_white"] = gr.Checkbox(label="흰색 배경 투명화 (스티커 효과)", value=False)
        c["white_thresh"] = gr.Slider(
            label="배경 제거 민감도", minimum=200, maximum=252, step=1, value=238, visible=False
        )
    with nav_row():
        return primary_button("다음 (컬러 · 소재)")


# ---------------------------------------------------------------------------
# 2단계 · 색상, 패턴과 소재
# ---------------------------------------------------------------------------
def _build_step2(c: Controls) -> tuple[gr.Button, gr.Button]:
    """패키지 색상, 표면 패턴과 마감을 선택하는 두 번째 단계를 구성합니다."""
    step_header("STEP 02 · COLOR, PATTERN &amp; FINISH", "컬러 · 패턴 · 소재")
    c["palette_name"] = gr.Dropdown(label="본체 컬러 / 패턴", choices=UNIFIED_PALETTE_CHOICES, value="포슬린 아이보리")
    with gr.Row():
        c["custom_color"] = gr.ColorPicker(label="직접 색상 선택", value="#FAF8F5", visible=False)
        c["pattern_repeat"] = gr.Slider(label="패턴 밀도", minimum=1, maximum=8, step=1, value=3, visible=False)
    c["pattern_img_path"] = gr.Image(label="커스텀 패턴 이미지 (자동 타일링)", type="filepath", height=104, visible=False)
    with gr.Row():
        c["finish_label"] = gr.Dropdown(label="표면 질감", choices=list(FINISH_MAP.keys()), value="새틴 실크")
        c["backdrop_name"] = gr.Dropdown(label="배경", choices=list(STUDIO_BACKDROPS.keys()), value="갤러리 아이보리")
    with gr.Row():
        c["cap_label"] = gr.Dropdown(label="캡 · 손잡이 컬러", choices=list(CAP_COLOR_MAP.keys()), value="샴페인 골드")
        c["auto_rotate"] = gr.Checkbox(label="360° 자동 회전", value=True)
    with nav_row():
        prev_btn = secondary_button("이전 (패키지)")
        next_btn = primary_button("다음 (형태 · 세부조정)")
    return prev_btn, next_btn


# ---------------------------------------------------------------------------
# 3단계 · 패키지 형태별 세부 설정
# ---------------------------------------------------------------------------
def _build_shape_groups(c: Controls) -> dict[str, Any]:
    """각 패키지 형태의 조절 항목을 만들고 표시 여부를 제어할 그룹을 반환합니다."""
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
        c["apply_all_sides"] = gr.Checkbox(label="뒷면 · 옆면에도 디자인 반복", value=False)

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

    # 향수병과 스프레이가 공유하는 크기 조절 항목이며, 직접 설정 모드에서만 슬라이더를 표시합니다.
    with gr.Column(visible=True) as g["bottle_dims"]:
        with gr.Row(visible=False) as g["bottle_custom"]:
            c["bottle_radius"] = gr.Slider(label="용기 폭", minimum=0.45, maximum=1.10, step=0.03, value=0.76)
            c["bottle_height"] = gr.Slider(label="용기 높이", minimum=1.35, maximum=3.20, step=0.05, value=2.15)
        with gr.Row():
            c["label_wrap_deg"] = gr.Slider(label="라벨 감싸기(°)", minimum=90, maximum=360, step=10, value=190)
            c["label_height_ratio"] = gr.Slider(label="라벨 높이", minimum=0.35, maximum=0.92, step=0.02, value=0.70)
        c["label_transparent"] = gr.Checkbox(label="라벨 배경 투명화", value=False)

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


def _build_step3(c: Controls) -> tuple[dict[str, Any], gr.Button, gr.Button]:
    """선택한 패키지의 규격, 형태와 아트워크 위치를 조정하는 단계를 구성합니다."""
    step_header(
        "STEP 03 · SPEC &amp; DETAILS",
        "규격 · 형태 · 디테일 커스텀",
        "선택한 패키지의 표준 규격과 비율, 마감 디테일(캡·뚜껑·모서리) 및 아트워크 위치를 세밀하게 다듬으세요.",
    )
    groups = _build_shape_groups(c)
    with gr.Row():
        c["img_scale"] = gr.Slider(label="아트워크 크기", minimum=0.3, maximum=1.2, step=0.02, value=0.86)
        c["img_offset_y"] = gr.Slider(label="상하 위치", minimum=-1.0, maximum=1.0, step=0.05, value=0.0)
    with nav_row():
        prev_btn = secondary_button("이전 (컬러 · 소재)")
        home_btn = secondary_button("처음으로 (패키지)")
    return groups, prev_btn, home_btn


# ---------------------------------------------------------------------------
# 탭 구성
# ---------------------------------------------------------------------------
def _wire_visibility(c: Controls, g: dict[str, Any]) -> None:
    """선택한 패키지와 프리셋에 따라 관련 조절 항목의 표시 상태를 연결합니다."""
    c["product_choice"].change(
        fn=on_silhouette_change,
        inputs=[c["product_choice"]],
        outputs=[g["box"], g["perfume"], g["spray"], g["bottle_dims"], g["tin"], g["cup"], g["bag"]],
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
        inputs=[c["palette_name"]],
        outputs=[c["custom_color"], c["pattern_img_path"], c["pattern_repeat"]],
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
                    s1_next = _build_step1(controls)
                with wizard_step_body(visible=False) as step2:
                    s2_prev, s2_next = _build_step2(controls)
                with wizard_step_body(visible=False) as step3:
                    groups, s3_prev, s3_home = _build_step3(controls)

            # 오른쪽 실시간 3D 패키지 미리보기
            with gr.Column(scale=7, elem_classes=["stage-col"]):
                mockup_viewer = gr.HTML(value=build_default_mockup_html())

    missing = set(MOCKUP_PARAMS) - controls.keys()
    assert not missing, f"Packaging controls missing for: {sorted(missing)}"
    assert set(MOCKUP_PARAMS) == set(DEFAULT_MOCKUP_KWARGS), "DEFAULT_MOCKUP_KWARGS out of sync"

    wire_wizard(
        stepper,
        [step1, step2, step3],
        PKG_STEP_LABELS,
        [(s1_next, 2), (s2_prev, 1), (s2_next, 3), (s3_prev, 2), (s3_home, 1)],
    )
    _wire_visibility(controls, groups)

    mockup_inputs = [controls[name] for name in MOCKUP_PARAMS]
    for ctrl in mockup_inputs:
        ctrl.change(fn=build_mockup_view, inputs=mockup_inputs, outputs=[mockup_viewer])

    return PackagingTab(mockup_img=controls["mockup_img_path"])
