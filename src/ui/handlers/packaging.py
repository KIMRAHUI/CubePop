"""탭 02의 Three.js 목업 설정을 구성하고 패키지 형태별 조절 항목을 갱신합니다."""

from __future__ import annotations

import logging
import secrets
from typing import Any, Optional

import gradio as gr

from ... import config
from ...packaging import generate_package_pattern, list_demo_patterns
from ...viewers import build_package_mockup_html
from ..guards import clamp_float, safe_remove_white_background, sanitize_hex_color, validate_image_file
from ..library import save_pattern_export, to_data_url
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
    UNIFIED_PALETTE_CHOICES,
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


def on_artwork_source_change(source: str):
    """1단계 아트워크 입력 방식(직접 업로드 / AI 패턴·그림 생성)에 따라 영역을 전환합니다."""
    is_ai = source == "AI 패턴 · 그림 생성"
    return gr.update(visible=not is_ai), gr.update(visible=is_ai)


def on_demo_modes_change(selected_modes: list[str] | None):
    """데모 모드에서 선택한 생성 모드(반복 패턴 / 한 장 그림)에 맞춰 예시 드롭다운을 표시합니다."""
    modes = selected_modes or []
    return gr.update(visible=("반복 패턴" in modes)), gr.update(visible=("한 장 그림" in modes))


def build_alert_modal_html(title: str, body: str, button_label: str = "확인") -> str:
    """메종 큐브팝 스타일의 안내 모달 HTML을 생성합니다(매 호출 고유 nonce로 재표시 보장)."""
    nonce = secrets.token_hex(4)
    return (
        f'<div class="maison-modal-backdrop" data-nonce="{nonce}" role="dialog" aria-modal="true" '
        f'onclick="if(event.target===this){{this.remove();}}">'
        f'  <div class="maison-modal-card">'
        f'    <div class="maison-modal-emblem"><span></span></div>'
        f'    <div class="maison-modal-eyebrow">MAISON CUBEPOP · ATELIER NOTICE</div>'
        f'    <h2 class="maison-modal-title">{title}</h2>'
        f'    <p class="maison-modal-body">{body}</p>'
        f'    <button type="button" class="maison-modal-btn" '
        f'            onclick="var m=this.closest(\'.maison-modal-backdrop\');if(m)m.remove();">'
        f'      {button_label}'
        f'    </button>'
        f'  </div>'
        f'</div>'
    )


def _no_change_ai_outputs(modal_html: str = ""):
    """AI 패턴 생성을 건너뛸 때 9개 출력 슬롯(7개 UI + 프리뷰 유지 + 모달)을 반환합니다."""
    return (*tuple(gr.update() for _ in range(8)), modal_html)


def _no_change_demo_outputs():
    """데모 예시 적용을 건너뛸 때 7개 출력 슬롯을 그대로 유지합니다."""
    return tuple(gr.update() for _ in range(7))


def _palette_update_for_ai(
    want_tile: bool,
    current_palette: Optional[str] = None,
    last_base_palette: Optional[str] = None,
):
    """반복 패턴 적용 여부에 따라 본체 컬러 드롭다운 선택지와 값을 갱신합니다.

    - 반복 패턴 적용 시: 드롭다운에 "AI 반복 패턴" 항목을 동적으로 추가해 선택합니다.
    - 한 장 그림만 적용 시: 사용자가 골라 둔 본체 컬러를 보존하고, 직전이 AI 반복 패턴이었다면
      그 전에 선택했던 기본 컬러(last_base_palette)로 되돌립니다.
    """
    if want_tile:
        return gr.update(choices=[*UNIFIED_PALETTE_CHOICES, AI_PATTERN_LABEL], value=AI_PATTERN_LABEL)
    if current_palette and current_palette != AI_PATTERN_LABEL and current_palette in UNIFIED_PALETTE_CHOICES:
        preserved = current_palette
    elif last_base_palette and last_base_palette in UNIFIED_PALETTE_CHOICES:
        preserved = last_base_palette
    else:
        preserved = "포슬린 아이보리"
    return gr.update(choices=list(UNIFIED_PALETTE_CHOICES), value=preserved)


def on_generate_ai_pattern(
    prompt_text: str,
    selected_modes: list[str] | None,
    current_palette: Optional[str] = None,
    last_base_palette: Optional[str] = None,
):
    """SDXL-Turbo로 반복 패턴 및/또는 한 장 그림을 생성해 목업과 PNG 다운로드 슬롯에 반영합니다.

    - 프롬프트 미입력 시 메종 안내 모달("프롬프트를 입력해주세요")을 띄우고 생성을 중단합니다.
    - 반복 패턴만 선택: 반복 패턴 적용 + 기존 한 장 그림 해제 + 반복 패턴 PNG 1장 제공
    - 한 장 그림만 선택: 한 장 그림 적용 + 기존 반복 패턴 해제(사용자 본체 컬러 보존) + 한 장 그림 PNG 1장 제공
    - 둘 다 선택: 반복 패턴과 한 장 그림을 모두 생성·적용 + PNG 2장 모두 제공
    """
    if config.DEMO_MODE:
        gr.Warning("웹 데모에서는 아래 예시 AI 패턴을 선택해 적용해 주세요.")
        return _no_change_ai_outputs()

    clean_prompt = (prompt_text or "").strip()
    if not clean_prompt:
        modal = build_alert_modal_html(
            "프롬프트를 입력해주세요",
            "원하시는 패턴이나 그림 설명을 입력한 뒤<br/><strong>AI 패턴 · 그림 생성</strong> 버튼을 눌러주세요.",
        )
        return _no_change_ai_outputs(modal_html=modal)

    modes = selected_modes or []
    want_tile = "반복 패턴" in modes
    want_single = "한 장 그림" in modes
    if not want_tile and not want_single:
        modal = build_alert_modal_html(
            "생성 모드를 선택해주세요",
            "<strong>반복 패턴</strong> 또는 <strong>한 장 그림</strong> 중<br/>하나 이상을 체크해 주세요.",
        )
        return _no_change_ai_outputs(modal_html=modal)

    try:
        seed = secrets.randbelow(1_000_000)
        tile_path: Optional[str] = None
        single_path: Optional[str] = None

        if want_tile:
            tile_img, _ = generate_package_pattern(
                prompt_text=clean_prompt,
                mode="tile",
                steps=4,
                seed=seed,
            )
            tile_path = save_pattern_export(tile_img, prefix="pkg_tile")

        if want_single:
            single_img, _ = generate_package_pattern(
                prompt_text=clean_prompt,
                mode="single",
                steps=4,
                seed=seed + 1,
            )
            single_path = save_pattern_export(single_img, prefix="pkg_single")

        palette_upd = _palette_update_for_ai(bool(tile_path), current_palette, last_base_palette)
        return (
            palette_upd,
            tile_path,
            single_path,
            gr.update(value=tile_path, visible=bool(tile_path)),
            gr.update(value=single_path, visible=bool(single_path)),
            gr.update(value=tile_path, visible=bool(tile_path)),
            gr.update(value=single_path, visible=bool(single_path)),
            gr.update(),
            "",
        )
    except Exception as exc:
        logger.exception("AI pattern generation failed")
        gr.Warning(f"AI 패턴 생성 중 오류가 발생했습니다: {exc}")
        return _no_change_ai_outputs()


def refresh_mockup_if_no_alert(alert_html: str, *mockup_args):
    """안내 모달이 표시된 경우 3D 프리뷰를 다시 그리지 않고 유지하며, 정상 생성 시에만 갱신합니다."""
    if alert_html:
        return gr.update()
    return build_mockup_view(*mockup_args)


def on_apply_demo_pattern(
    selected_modes: list[str] | None,
    tile_label: Optional[str] = None,
    single_label: Optional[str] = None,
    current_palette: Optional[str] = None,
    last_base_palette: Optional[str] = None,
):
    """데모 모드에서 선택한 모드(반복 패턴 / 한 장 그림 / 둘 다)에 맞춰 예시 PNG를 적용합니다."""
    modes = selected_modes or []
    want_tile = "반복 패턴" in modes
    want_single = "한 장 그림" in modes
    if not want_tile and not want_single:
        gr.Warning("반복 패턴 또는 한 장 그림 중 하나 이상을 선택해 주세요.")
        return _no_change_demo_outputs()

    items = list_demo_patterns()
    by_label = {item.label: item for item in items}

    tile_path: Optional[str] = None
    single_path: Optional[str] = None
    if want_tile:
        item = by_label.get(tile_label or "") or next((it for it in items if it.mode == "tile"), None)
        if item is not None:
            tile_path = str(item.path)
    if want_single:
        item = by_label.get(single_label or "") or next((it for it in items if it.mode == "single"), None)
        if item is not None:
            single_path = str(item.path)

    palette_upd = _palette_update_for_ai(bool(tile_path), current_palette, last_base_palette)
    return (
        palette_upd,
        tile_path,
        single_path,
        gr.update(value=tile_path, visible=bool(tile_path)),
        gr.update(value=single_path, visible=bool(single_path)),
        gr.update(value=tile_path, visible=bool(tile_path)),
        gr.update(value=single_path, visible=bool(single_path)),
    )
