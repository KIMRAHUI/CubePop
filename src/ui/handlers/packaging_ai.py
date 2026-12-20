"""탭 02(패키징 부티크)의 AI 패턴·그림 생성, ZeroGPU 사전 로딩 및 데모 예시 핸들러입니다."""

from __future__ import annotations

import logging
import secrets
from typing import Optional

import gradio as gr

from ... import config
from ...packaging import (
    check_and_record_rate_limit,
    generate_package_pattern,
    list_demo_patterns,
    validate_pattern_prompt,
)
from ..library import save_pattern_export
from ..presets import AI_PATTERN_LABEL, UNIFIED_PALETTE_CHOICES

logger = logging.getLogger("cubepop.ui.packaging.ai")

try:
    import spaces  # type: ignore[import-not-found]

    _zerogpu_pattern_decorator = spaces.GPU(duration=30)
    _HAS_SPACES = True
except ImportError:
    _HAS_SPACES = False

    def _zerogpu_pattern_decorator(fn):
        return fn


# ZeroGPU 사전 로딩 실패 시 앱을 중단시키지 않고 예시 패턴 전용 모드로 안전하게 대체합니다.
_ZEROGPU_PRELOAD_FAILED = False


def preload_zerogpu_sdxl_turbo() -> bool:
    """HF Space ZeroGPU 환경에서는 앱 시작 시점(GPU 함수 밖)에 SDXL-Turbo를 미리 로드합니다.

    ``@spaces.GPU(duration=30)`` 안에서 약 7GB 모델을 처음 다운로드하면 제한 시간을 넘겨 실패할 수
    있으므로, ``DEMO_MODE + DEMO_ALLOW_AI_PATTERN + spaces`` 조건에서만 전역 사전 로딩을 수행합니다.
    로컬 8GB GPU 경로는 기존처럼 첫 생성 시 지연 로딩 + CPU 오프로딩을 유지합니다.
    """
    global _ZEROGPU_PRELOAD_FAILED
    if not (config.DEMO_MODE and config.DEMO_ALLOW_AI_PATTERN and _HAS_SPACES):
        return False

    try:
        from ...reels.background import get_sdxl_turbo_pipe

        logger.info("Preloading SDXL-Turbo pipeline on CPU for ZeroGPU startup...")
        get_sdxl_turbo_pipe(use_cpu_offload=False)
        _ZEROGPU_PRELOAD_FAILED = False
        return True
    except Exception as exc:
        logger.warning("ZeroGPU SDXL-Turbo preload failed; falling back to preset examples: %s", exc)
        _ZEROGPU_PRELOAD_FAILED = True
        return False


def can_use_demo_ai_pattern() -> bool:
    """현재 실행 환경에서 프롬프트 기반 AI 패턴·그림 직접 생성을 노출할 수 있는지 반환합니다."""
    if not config.DEMO_MODE:
        return True
    return bool(config.DEMO_ALLOW_AI_PATTERN and not _ZEROGPU_PRELOAD_FAILED)


def on_artwork_source_change(source: str):
    """아트워크 입력 방식(직접 업로드 / AI 패턴·그림 생성)에 따라 영역을 전환합니다."""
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


def _no_change_ai_outputs(modal_html: str = "", rate_state: Optional[list[float]] = None):
    """AI 패턴 생성을 건너뛸 때 10개 출력 슬롯(7개 UI + 프리뷰 유지 + 모달 + 세션 기록)을 반환합니다."""
    return (*tuple(gr.update() for _ in range(8)), modal_html, gr.update() if rate_state is None else rate_state)


def _no_change_demo_outputs():
    """데모 예시 적용을 건너뛸 때 7개 출력 슬롯을 그대로 유지합니다."""
    return tuple(gr.update() for _ in range(7))


@_zerogpu_pattern_decorator
def _run_pattern_inference(
    clean_prompt: str,
    want_tile: bool,
    want_single: bool,
    seed: int,
    use_zerogpu: bool,
):
    """실제 GPU 추론만 수행합니다(HF Space ZeroGPU에서는 사전 로드된 파이프라인을 .to('cuda')로 실행)."""
    tile_img = None
    single_img = None
    if want_tile:
        tile_img, _ = generate_package_pattern(
            prompt_text=clean_prompt,
            mode="tile",
            steps=4,
            seed=seed,
            zerogpu=use_zerogpu,
        )
    if want_single:
        single_img, _ = generate_package_pattern(
            prompt_text=clean_prompt,
            mode="single",
            steps=4,
            seed=seed + 1,
            zerogpu=use_zerogpu,
        )
    return tile_img, single_img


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
    rate_timestamps: Optional[list[float]] = None,
):
    """SDXL-Turbo로 반복 패턴 및/또는 한 장 그림을 생성해 목업과 PNG 다운로드 슬롯에 반영합니다.

    - 프롬프트 공백·100자 초과·금지어 차단 시 메종 안내 모달을 띄우고 GPU를 점유하지 않습니다.
    - 데모 모드(``CUBEPOP_DEMO_ALLOW_AI_PATTERN=1``)에서는 세션당 10분에 5회로 생성 횟수를 제한합니다.
    """
    if not can_use_demo_ai_pattern():
        gr.Warning("웹 데모에서는 아래 예시 AI 패턴을 선택해 적용해 주세요.")
        return _no_change_ai_outputs(rate_state=rate_timestamps)

    ok, err_title, err_body = validate_pattern_prompt(prompt_text)
    if not ok:
        modal = build_alert_modal_html(err_title, err_body)
        return _no_change_ai_outputs(modal_html=modal, rate_state=rate_timestamps)

    modes = selected_modes or []
    want_tile = "반복 패턴" in modes
    want_single = "한 장 그림" in modes
    if not want_tile and not want_single:
        modal = build_alert_modal_html(
            "생성 모드를 선택해주세요",
            "<strong>반복 패턴</strong> 또는 <strong>한 장 그림</strong> 중<br/>하나 이상을 체크해 주세요.",
        )
        return _no_change_ai_outputs(modal_html=modal, rate_state=rate_timestamps)

    next_rate = list(rate_timestamps or [])
    if config.DEMO_MODE:
        allowed, next_rate, wait_sec = check_and_record_rate_limit(rate_timestamps)
        if not allowed:
            wait_min = max(1, (wait_sec + 59) // 60)
            modal = build_alert_modal_html(
                "잠시 후 다시 시도해주세요",
                f"공개 데모 서버 보호를 위해 <strong>10분당 5회</strong>까지 생성할 수 있습니다."
                f"<br/>약 <strong>{wait_min}분</strong> 뒤에 다시 시도하거나, 아래 예시 패턴을 먼저 체험해 보세요.",
            )
            return _no_change_ai_outputs(modal_html=modal, rate_state=next_rate)

    clean_prompt = (prompt_text or "").strip()
    use_zerogpu = bool(config.DEMO_MODE and _HAS_SPACES)
    try:
        seed = secrets.randbelow(1_000_000)
        tile_img, single_img = _run_pattern_inference(
            clean_prompt, want_tile, want_single, seed, use_zerogpu
        )
        tile_path = save_pattern_export(tile_img, prefix="pkg_tile") if tile_img is not None else None
        single_path = save_pattern_export(single_img, prefix="pkg_single") if single_img is not None else None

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
            next_rate,
        )
    except Exception as exc:
        logger.exception("AI pattern generation failed")
        gr.Warning(f"AI 패턴 생성 중 오류가 발생했습니다: {exc}")
        return _no_change_ai_outputs(rate_state=rate_timestamps)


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
