"""탭 02의 Three.js 목업 설정을 구성하고 패키지 형태별 조절 항목을 갱신합니다."""

from __future__ import annotations

import logging
from typing import Any, Optional

import gradio as gr

from ...viewers import build_package_mockup_html
from ..guards import clamp_float, safe_remove_white_background, sanitize_hex_color, validate_image_file
from ..library import to_data_url
from ..presets import (
    AI_PATTERN_LABEL,
    BAG_SPEC_PRESETS,
    BOX_CORNER_MAP,
    BOX_PRESETS_EXT,
    CAP_COLOR_MAP,
    CUP_LID_MAP,
    CUP_SPEC_PRESETS,
    CUSTOM_COLOR_LABEL,
    CUSTOM_SPEC_LABEL,
    FINISH_MAP,
    NOZZLE_STYLE_MAP,
    PALETTE_PATTERN_MAP,
    PALETTE_SWATCHES,
    PERFUME_CAP_MAP,
    PERFUME_SHAPE_MAP,
    PERFUME_SPEC_PRESETS,
    SILHOUETTE_MAP,
    SPRAY_SPEC_PRESETS,
    STUDIO_BACKDROPS,
    TIN_SHAPE_MAP,
    TIN_SPEC_PRESETS,
)
from .packaging_ai import (
    _HAS_SPACES,
    _zerogpu_pattern_decorator,
    build_alert_modal_html,
    can_use_demo_ai_pattern,
    on_apply_demo_pattern,
    on_artwork_source_change,
    on_demo_modes_change,
    on_generate_ai_pattern,
    preload_zerogpu_sdxl_turbo,
)

logger = logging.getLogger("cubepop.ui.packaging")

# 첫 화면에서 사용할 조절 항목의 초기값이며, 키는 build_mockup_view 매개변수와 일치합니다.
DEFAULT_MOCKUP_KWARGS: dict[str, Any] = {
    "product_choice": '향수 보틀',
    "mockup_img_path": None,
    "remove_white": False,
    "white_thresh": 238,
    "palette_name": '포슬린 아이보리',
    "custom_color": '#FAF8F5',
    "pattern_img_path": None,
    "single_art_img_path": None,
    "pattern_repeat": 3,
    "finish_label": '새틴 실크',
    "backdrop_name": '갤러리 아이보리',
    "auto_rotate": True,
    "box_preset": '화장품 단상자 · 세로형 (60×120×40mm)',
    "box_corner_label": '각진 모서리',
    "box_w": 1.6,
    "box_h": 2.6,
    "box_d": 0.9,
    "apply_all_sides": False,
    "perfume_spec": '50ml 스탠다드 (58×100mm)',
    "perfume_shape_label": '사각 유리 보틀',
    "perfume_cap_label": '스퀘어 메탈 캡',
    "spray_spec": '100ml 페이셜 미스트 (Ø42×145mm)',
    "nozzle_label": '캡형 미스트 스프레이',
    "cap_label": '샴페인 골드',
    "bottle_radius": 0.72,
    "bottle_height": 2.25,
    "show_cap": True,
    "label_wrap_deg": 190,
    "label_height_ratio": 0.72,
    "label_transparent": False,
    "tin_spec": '스탠다드 쿠키 틴 (Ø150×65mm)',
    "tin_shape_label": '원형 틴케이스',
    "tin_radius": 1.25,
    "tin_height": 0.85,
    "cup_spec": '12oz 톨 · 360ml (Ø88×112mm)',
    "cup_lid_label": '플랫 리드',
    "cup_radius": 0.76,
    "cup_height": 2.15,
    "bag_spec": 'M · 부티크 스탠다드 (250×280×110mm)',
    "bag_w": 2.1,
    "bag_h": 2.4,
    "bag_d": 0.92,
    "img_scale": 0.86,
    "img_offset_y": 0.0,
}


def build_mockup_view(
    product_choice: str,
    mockup_img_path: Optional[str],
    remove_white: bool,
    white_thresh: int,
    palette_name: str,
    custom_color: str,
    pattern_img_path: Optional[str],
    single_art_img_path: Optional[str],
    pattern_repeat: int,
    finish_label: str,
    backdrop_name: str,
    auto_rotate: bool,
    # 제품 박스 설정
    box_preset: str,
    box_corner_label: str,
    box_w: float,
    box_h: float,
    box_d: float,
    apply_all_sides: bool,
    # 향수병 설정
    perfume_spec: str,
    perfume_shape_label: str,
    perfume_cap_label: str,
    # 스프레이 용기 설정
    spray_spec: str,
    nozzle_label: str,
    cap_label: str,
    bottle_radius: float,
    bottle_height: float,
    show_cap: bool,
    label_wrap_deg: int,
    label_height_ratio: float,
    label_transparent: bool,
    # 틴케이스 설정
    tin_spec: str,
    tin_shape_label: str,
    tin_radius: float,
    tin_height: float,
    # 종이컵 설정
    cup_spec: str,
    cup_lid_label: str,
    cup_radius: float,
    cup_height: float,
    # 쇼핑백 설정
    bag_spec: str,
    bag_w: float,
    bag_h: float,
    bag_d: float,
    # 아트워크 배치 설정
    img_scale: float,
    img_offset_y: float,
) -> str:
    """사용자 입력을 패키지 설정으로 변환해 3D 목업 미리보기 HTML을 만듭니다."""
    product_type = SILHOUETTE_MAP.get(product_choice, "spray")

    raw_bytes, img_err = validate_image_file(mockup_img_path)
    if img_err:
        gr.Warning(img_err)
    image_data_url = None
    if raw_bytes is not None:
        processed = (
            safe_remove_white_background(raw_bytes, threshold=int(clamp_float(white_thresh, 180, 254, 238)))
            if remove_white
            else raw_bytes
        )
        image_data_url = to_data_url(processed, "image/png")

    pattern_type = PALETTE_PATTERN_MAP.get(palette_name, "none")
    safe_custom_hex = sanitize_hex_color(custom_color, fallback="#FAF8F5")
    base_color = PALETTE_SWATCHES.get(palette_name) or (safe_custom_hex if palette_name == CUSTOM_COLOR_LABEL else "#FAF8F5")
    studio_bg = STUDIO_BACKDROPS.get(backdrop_name, "#F6F3ED")
    finish = FINISH_MAP.get(finish_label, "matte")
    cap_hex = CAP_COLOR_MAP.get(cap_label, "#111111")

    pattern_data_url = None
    if pattern_type == "custom":
        pat_bytes, pat_err = validate_image_file(pattern_img_path)
        if pat_err:
            gr.Warning(f"패턴 이미지 오류: {pat_err}")
        elif pat_bytes is not None:
            pattern_data_url = to_data_url(pat_bytes, "image/png")

    single_art_data_url = None
    if single_art_img_path:
        art_bytes, art_err = validate_image_file(single_art_img_path)
        if art_err:
            gr.Warning(f"전면 아트워크 오류: {art_err}")
        elif art_bytes is not None:
            single_art_data_url = to_data_url(art_bytes, "image/png")

    config: dict[str, Any] = {
        "product_type": product_type,
        "image_url": image_data_url,
        "base_color": base_color,
        "pattern_type": pattern_type,
        "pattern_image_url": pattern_data_url,
        "single_art_url": single_art_data_url,
        "pattern_repeat": int(pattern_repeat),
        "finish": finish,
        "studio_bg": studio_bg,
        "auto_rotate": auto_rotate,
        "img_scale": img_scale,
        "img_offset_y": img_offset_y,
        "cap_color": cap_hex,
    }

    if product_type == "box":
        dims = BOX_PRESETS_EXT.get(box_preset)
        bw, bh, bd = dims if dims else (box_w, box_h, box_d)
        config.update(
            {
                "box_w": bw,
                "box_h": bh,
                "box_d": bd,
                "box_corner": BOX_CORNER_MAP.get(box_corner_label, "sharp"),
                "apply_all_sides": apply_all_sides,
            }
        )
    elif product_type == "tin":
        tdims = TIN_SPEC_PRESETS.get(tin_spec)
        tr, th = tdims if tdims else (tin_radius, tin_height)
        config.update(
            {
                "tin_shape": TIN_SHAPE_MAP.get(tin_shape_label, "round"),
                "tin_radius": tr,
                "tin_height": th,
            }
        )
    elif product_type == "cup":
        cdims = CUP_SPEC_PRESETS.get(cup_spec)
        cr, ch = cdims if cdims else (cup_radius, cup_height)
        config.update(
            {
                "cup_lid": CUP_LID_MAP.get(cup_lid_label, "flat"),
                "cup_radius": cr,
                "cup_height": ch,
                "label_wrap_deg": int(label_wrap_deg),
                "label_height_ratio": label_height_ratio,
                "label_transparent": label_transparent,
            }
        )
    elif product_type == "bag":
        bdims = BAG_SPEC_PRESETS.get(bag_spec)
        gw, gh, gd = bdims if bdims else (bag_w, bag_h, bag_d)
        config.update(
            {
                "bag_w": gw,
                "bag_h": gh,
                "bag_d": gd,
                "apply_all_sides": apply_all_sides,
            }
        )
    elif product_type == "perfume":
        pdims = PERFUME_SPEC_PRESETS.get(perfume_spec)
        pr, ph = pdims if pdims else (bottle_radius, bottle_height)
        config.update(
            {
                "perfume_shape": PERFUME_SHAPE_MAP.get(perfume_shape_label, "square"),
                "perfume_cap": PERFUME_CAP_MAP.get(perfume_cap_label, "square_cap"),
                "bottle_radius": pr,
                "bottle_height": ph,
                "label_wrap_deg": int(label_wrap_deg),
                "label_height_ratio": label_height_ratio,
                "label_transparent": label_transparent,
                "label_bg_color": "#FAF8F5",
            }
        )
    else:
        sdims = SPRAY_SPEC_PRESETS.get(spray_spec)
        sr, sh = sdims if sdims else (bottle_radius, bottle_height)
        config.update(
            {
                "nozzle_style": NOZZLE_STYLE_MAP.get(nozzle_label, "atomizer"),
                "bottle_radius": sr,
                "bottle_height": sh,
                "show_cap": show_cap,
                "label_wrap_deg": int(label_wrap_deg),
                "label_height_ratio": label_height_ratio,
                "label_transparent": label_transparent,
                "label_bg_color": "#FAF8F5",
            }
        )

    return build_package_mockup_html(config, height=698)


def build_default_mockup_html() -> str:
    """기본 패키지 설정으로 초기 3D 목업 HTML을 생성합니다."""
    return build_mockup_view(**DEFAULT_MOCKUP_KWARGS)


def on_silhouette_change(product_choice: str):
    """선택한 패키지 형태에 맞춰 1단계 규격 그룹과 3단계 마무리 옵션의 표시 여부를 반환합니다."""
    ptype = SILHOUETTE_MAP.get(product_choice, "perfume")
    is_bottle = ptype in ("perfume", "spray")
    return (
        gr.update(visible=(ptype == "box")),
        gr.update(visible=(ptype == "perfume")),
        gr.update(visible=(ptype == "spray")),
        gr.update(visible=is_bottle),
        gr.update(visible=(ptype == "tin")),
        gr.update(visible=(ptype == "cup")),
        gr.update(visible=(ptype == "bag")),
        gr.update(visible=(ptype == "box")),
        gr.update(visible=is_bottle),
    )


def on_custom_spec_change(spec_label: str):
    """직접 커스텀 규격을 선택한 경우 크기 조절 슬라이더를 표시합니다."""
    return gr.update(visible=(spec_label == CUSTOM_SPEC_LABEL))


def on_palette_change(palette_name: str, last_base_palette: str = "포슬린 아이보리"):
    """선택한 팔레트에 따라 직접 색상 선택기와 패턴 밀도를 표시하고, 마지막 기본 컬러를 기억합니다."""
    ptype = PALETTE_PATTERN_MAP.get(palette_name, "none")
    remembered = palette_name if palette_name != AI_PATTERN_LABEL else (last_base_palette or "포슬린 아이보리")
    return (
        gr.update(visible=(palette_name == CUSTOM_COLOR_LABEL)),
        gr.update(visible=(ptype != "none")),
        remembered,
    )


def on_remove_white_change(enabled: bool):
    """흰색 배경 제거 민감도 조절 항목을 표시하고 라벨 배경 투명화 상태를 반환합니다."""
    return gr.update(visible=enabled), enabled


def refresh_mockup_if_no_alert(alert_html: str, *mockup_args):
    """안내 모달이 표시된 경우 3D 프리뷰를 다시 그리지 않고 유지하며, 정상 생성 시에만 갱신합니다."""
    if alert_html:
        return gr.update()
    return build_mockup_view(*mockup_args)


__all__ = [
    "DEFAULT_MOCKUP_KWARGS",
    "_HAS_SPACES",
    "_zerogpu_pattern_decorator",
    "build_alert_modal_html",
    "build_default_mockup_html",
    "build_mockup_view",
    "can_use_demo_ai_pattern",
    "on_apply_demo_pattern",
    "on_artwork_source_change",
    "on_custom_spec_change",
    "on_demo_modes_change",
    "on_generate_ai_pattern",
    "on_palette_change",
    "on_remove_white_change",
    "on_silhouette_change",
    "preload_zerogpu_sdxl_turbo",
    "refresh_mockup_if_no_alert",
]
