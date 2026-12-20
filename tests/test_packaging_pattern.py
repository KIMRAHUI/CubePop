"""패키지 AI 패턴 생성 모듈(src/packaging/pattern.py)과 Three.js 텍스처 설정 단위 테스트입니다."""

from __future__ import annotations

import io
import threading
import time
from pathlib import Path

import pytest
import torch
from PIL import Image

from src.packaging import (
    MAX_PATTERN_PROMPT_LEN,
    check_and_record_rate_limit,
    circular_conv2d_padding,
    extract_palette_color_prompt,
    list_demo_patterns,
    translate_pattern_prompt,
    validate_pattern_prompt,
)
from src.reels.background import SDXL_TURBO_LOCK
from src.ui.handlers.packaging import (
    DEFAULT_MOCKUP_KWARGS,
    _zerogpu_pattern_decorator,
    build_mockup_view,
    on_apply_demo_pattern,
    on_generate_ai_pattern,
)
from src.ui.presets import AI_PATTERN_LABEL, UNIFIED_PALETTE_CHOICES


def _build_tiny_conv_net() -> torch.nn.Sequential:
    """padding_mode 전환·원복을 CPU에서 검증하기 위한 소형 Conv2d 네트워크를 만듭니다."""
    return torch.nn.Sequential(
        torch.nn.Conv2d(3, 4, kernel_size=3, padding=1, padding_mode="zeros"),
        torch.nn.ReLU(),
        torch.nn.Conv2d(4, 3, kernel_size=3, padding=1, padding_mode="reflect"),
    )


def test_circular_conv2d_padding_switches_and_restores():
    """반복 패턴 컨텍스트 안에서만 circular로 바뀌고 종료 후 원래 padding_mode로 원복되는지 확인합니다."""
    net_a = _build_tiny_conv_net()
    net_b = _build_tiny_conv_net()

    with circular_conv2d_padding([net_a, net_b]) as count:
        assert count == 4
        assert net_a[0].padding_mode == "circular"
        assert net_a[2].padding_mode == "circular"
        assert net_b[0].padding_mode == "circular"
        assert net_b[2].padding_mode == "circular"

    assert net_a[0].padding_mode == "zeros"
    assert net_a[2].padding_mode == "reflect"
    assert net_b[0].padding_mode == "zeros"
    assert net_b[2].padding_mode == "reflect"


def test_circular_conv2d_padding_restores_even_on_exception():
    """생성 중 예외가 발생해도 원래 padding_mode가 반드시 원복되는지 확인합니다."""
    net = _build_tiny_conv_net()

    with pytest.raises(RuntimeError, match="boom"):
        with circular_conv2d_padding([net]):
            assert net[0].padding_mode == "circular"
            raise RuntimeError("boom")

    assert net[0].padding_mode == "zeros"
    assert net[2].padding_mode == "reflect"


def test_translate_pattern_prompt_tile_and_single():
    """한국어 패턴 설명이 반복 패턴/한 장 그림 모드와 고정 안전 문구를 포함한 영문 프롬프트로 변환되는지 확인합니다."""
    p_tile = translate_pattern_prompt("파스텔 별무늬", mode="tile", color_hint="warm cream color palette")
    assert "soft pastel" in p_tile
    assert "star motif pattern" in p_tile
    assert "seamless repeating tileable" in p_tile
    assert "warm cream color palette" in p_tile
    assert "original pattern, no text, no logo, no people" in p_tile

    p_single = translate_pattern_prompt("레트로 체크", mode="single")
    assert "retro vintage" in p_single
    assert "gingham plaid check" in p_single
    assert "package front illustration" in p_single
    assert "original pattern, no text, no logo, no people" in p_single


def test_extract_palette_color_prompt_from_image():
    """입력 이미지에서 대표 색상을 추출해 영문 팔레트 문자열을 반환하는지 확인합니다."""
    img = Image.new("RGB", (64, 64), color=(238, 224, 200))
    buf = io.BytesIO()
    img.save(buf, format="PNG")

    hint = extract_palette_color_prompt(buf.getvalue())
    assert "color palette" in hint
    assert any(k in hint for k in ("cream", "beige", "ivory"))


def test_build_mockup_view_renders_custom_repeat_pattern(tmp_path: Path):
    """커스텀 반복 패턴 이미지와 반복 밀도가 Three.js 목업 HTML에 정확히 렌더링되는지 확인합니다."""
    pat_file = tmp_path / "tile.png"
    Image.new("RGB", (64, 64), color=(240, 220, 190)).save(pat_file)

    kwargs = dict(
        DEFAULT_MOCKUP_KWARGS,
        product_choice="제품 박스",
        palette_name=AI_PATTERN_LABEL,
        pattern_img_path=str(pat_file),
        pattern_repeat=5,
    )
    html = build_mockup_view(**kwargs)
    assert "&quot;pattern_type&quot;: &quot;custom&quot;" in html
    assert "&quot;pattern_repeat&quot;: 5" in html
    assert "data:image/png;base64," in html
    assert "RepeatWrapping" in html


def test_demo_patterns_exist_and_apply_by_mode():
    """데모용 오리지널 예시 패턴 4종이 존재하고 반복/한 장/둘 다 선택 시 컬러 보존·다운로드가 올바른지 확인합니다."""
    assert AI_PATTERN_LABEL not in UNIFIED_PALETTE_CHOICES

    items = list_demo_patterns()
    assert len(items) == 4

    tile_item = next(it for it in items if it.mode == "tile")
    single_item = next(it for it in items if it.mode == "single")

    # 1) 반복 패턴만 선택: 드롭다운에 AI 반복 패턴 동적 추가·선택, 한 장 그림 해제, PNG 1개 표시
    pal, pat_path, art_path, tile_prev, single_prev, tile_dl, single_dl = on_apply_demo_pattern(
        ["반복 패턴"], tile_label=tile_item.label, current_palette="쿠튀르 블랙", last_base_palette="쿠튀르 블랙"
    )
    assert pal["value"] == AI_PATTERN_LABEL
    assert AI_PATTERN_LABEL in pal["choices"]
    assert pat_path == str(tile_item.path)
    assert art_path is None
    assert tile_prev["visible"] is True and single_prev["visible"] is False
    assert tile_dl["visible"] is True and tile_dl["value"] == str(tile_item.path)
    assert single_dl["visible"] is False

    # 2) 한 장 그림만 선택: 사용자가 고른 본체 컬러(쿠튀르 블랙) 보존, 반복 패턴 해제, PNG 1개 표시
    pal2, pat_path2, art_path2, tile_prev2, single_prev2, tile_dl2, single_dl2 = on_apply_demo_pattern(
        ["한 장 그림"], single_label=single_item.label, current_palette=AI_PATTERN_LABEL, last_base_palette="쿠튀르 블랙"
    )
    assert pal2["value"] == "쿠튀르 블랙"
    assert AI_PATTERN_LABEL not in pal2["choices"]
    assert pat_path2 is None
    assert art_path2 == str(single_item.path)
    assert tile_prev2["visible"] is False and single_prev2["visible"] is True
    assert tile_dl2["visible"] is False
    assert single_dl2["visible"] is True and single_dl2["value"] == str(single_item.path)

    # 3) 둘 다 선택: 반복 패턴 + 한 장 그림 동시 적용, PNG 다운로드 2개 모두 표시
    pal3, pat_path3, art_path3, tile_prev3, single_prev3, tile_dl3, single_dl3 = on_apply_demo_pattern(
        ["반복 패턴", "한 장 그림"],
        tile_label=tile_item.label,
        single_label=single_item.label,
        current_palette="파우더 로즈",
        last_base_palette="파우더 로즈",
    )
    assert pal3["value"] == AI_PATTERN_LABEL
    assert pat_path3 == str(tile_item.path)
    assert art_path3 == str(single_item.path)
    assert tile_prev3["visible"] is True and single_prev3["visible"] is True
    assert tile_dl3["visible"] is True and single_dl3["visible"] is True


def test_single_art_slot_preserves_user_logo(tmp_path: Path):
    """한 장 그림(single_art_img_path)과 1단계 사용자 로고(mockup_img_path)가 별도 슬롯으로 함께 렌더링되는지 확인합니다."""
    logo_file = tmp_path / "user_logo.png"
    art_file = tmp_path / "single_art.png"
    Image.new("RGBA", (64, 64), color=(255, 80, 80, 255)).save(logo_file)
    Image.new("RGB", (64, 64), color=(180, 210, 240)).save(art_file)

    kwargs = dict(
        DEFAULT_MOCKUP_KWARGS,
        product_choice="제품 박스",
        mockup_img_path=str(logo_file),
        single_art_img_path=str(art_file),
    )
    html = build_mockup_view(**kwargs)
    assert "&quot;image_url&quot;: &quot;data:image/png;base64," in html
    assert "&quot;single_art_url&quot;: &quot;data:image/png;base64," in html


def test_sdxl_turbo_lock_serializes_circular_padding():
    """공유 SDXL-Turbo 락이 동시 실행 스레드를 직렬화해 circular padding 누수를 막는지 확인합니다."""
    net = _build_tiny_conv_net()
    entered_circular = threading.Event()
    observed_modes: list[str] = []
    timeline: list[str] = []

    def pattern_worker():
        with SDXL_TURBO_LOCK:
            timeline.append("pattern_start")
            with circular_conv2d_padding([net]):
                entered_circular.set()
                time.sleep(0.05)
                assert net[0].padding_mode == "circular"
            timeline.append("pattern_end")

    def reels_worker():
        assert entered_circular.wait(timeout=2.0)
        with SDXL_TURBO_LOCK:
            timeline.append("reels_start")
            observed_modes.append(net[0].padding_mode)
            observed_modes.append(net[2].padding_mode)
            timeline.append("reels_end")

    t1 = threading.Thread(target=pattern_worker)
    t2 = threading.Thread(target=reels_worker)
    t1.start()
    t2.start()
    t1.join(timeout=5.0)
    t2.join(timeout=5.0)

    assert timeline == ["pattern_start", "pattern_end", "reels_start", "reels_end"]
    assert observed_modes == ["zeros", "reflect"]


def test_generate_ai_pattern_empty_prompt_returns_modal(monkeypatch):
    """프롬프트를 비운 채 생성 버튼을 누르면 안내 모달 HTML을 반환하고 추론을 건너뛰는지 확인합니다."""
    from src import config

    monkeypatch.setattr(config, "DEMO_MODE", False)
    result = on_generate_ai_pattern("   ", ["반복 패턴"])
    assert len(result) == 10
    modal_html = result[-2]
    assert "maison-modal-backdrop" in modal_html
    assert "프롬프트를 입력해주세요" in modal_html


def test_safety_filter_blocks_banned_prompts_and_allows_original(monkeypatch):
    """한국어·영어 유해 표현과 실존 인물·유명 캐릭터·브랜드 요청을 차단하고 오리지널 패턴은 허용하는지 확인합니다."""
    from src import config

    blocked_samples = [
        "누드 일러스트 패턴",
        "bloody gore weapon pattern",
        "bomb attack dark pattern",
        "피카츄 별무늬 패턴",
        "마블 코믹스 패턴",
        "원피스 루피 패턴",
        "hello kitty pastel pattern",
        "샤넬 로고 체크 패턴",
        "Louis Vuitton monogram",
        "supreme logo pattern",
        "아이유 얼굴 일러스트",
        "portrait of elon musk",
    ]
    for text in blocked_samples:
        ok, title, _body = validate_pattern_prompt(text)
        assert not ok, f"차단되어야 할 프롬프트가 통과됨: {text}"
        assert title

    for safe_text in (
        "빈티지 그린 바탕에 골드 별무늬와 리본 크리스마스 패턴",
        "pastel lavender stars and delicate botanical leaves",
        "민트 화이트 깅엄 체크",
        "마블 패턴",
        "원피스 패턴",
        "peanut pattern",
        "peanuts pattern",
        "bath bomb 패키지",
        "supreme luxury gold pattern",
    ):
        ok, title, body = validate_pattern_prompt(safe_text)
        assert ok and not title and not body, f"정상 프롬프트가 오탐 차단됨: {safe_text}"

    # 핸들러에서도 금지어는 추론 없이 안내 모달을 반환해야 합니다.
    monkeypatch.setattr(config, "DEMO_MODE", True)
    monkeypatch.setattr(config, "DEMO_ALLOW_AI_PATTERN", True)
    res = on_generate_ai_pattern("피카츄 패턴", ["반복 패턴"])
    assert "maison-modal-backdrop" in res[-2]
    assert "허용되지 않는 요청입니다" in res[-2]


def test_safety_filter_enforces_prompt_max_length(monkeypatch):
    """100자를 초과하는 프롬프트를 차단하고 안내 모달을 반환하는지 확인합니다."""
    from src import config

    long_prompt = "별" * (MAX_PATTERN_PROMPT_LEN + 1)
    ok, title, _ = validate_pattern_prompt(long_prompt)
    assert not ok
    assert "너무 깁니다" in title

    monkeypatch.setattr(config, "DEMO_MODE", True)
    monkeypatch.setattr(config, "DEMO_ALLOW_AI_PATTERN", True)
    res = on_generate_ai_pattern(long_prompt, ["반복 패턴"])
    assert "maison-modal-backdrop" in res[-2]
    assert "100자" in res[-2]


def test_rate_limit_blocks_after_five_in_ten_minutes():
    """세션당 10분 5회 생성 제한이 6번째 요청을 차단하고 10분 경과 후 다시 허용하는지 확인합니다."""
    ts: list[float] = []
    for i in range(5):
        allowed, ts, wait_sec = check_and_record_rate_limit(ts, now=1000.0 + i * 10.0)
        assert allowed is True and wait_sec == 0

    allowed, ts_after, wait_sec = check_and_record_rate_limit(ts, now=1050.0)
    assert allowed is False
    assert wait_sec > 0
    assert len(ts_after) == 5

    # 첫 요청으로부터 10분(600초) 경과 후에는 다시 허용됩니다.
    allowed_later, ts_later, wait_later = check_and_record_rate_limit(ts_after, now=1601.0)
    assert allowed_later is True
    assert wait_later == 0
    assert len(ts_later) == 5


def test_demo_ai_pattern_ui_flag_toggles_prompt_and_keeps_examples(monkeypatch):
    """CUBEPOP_DEMO_ALLOW_AI_PATTERN 꺼짐/켜짐에 따라 프롬프트 UI가 분기되고 예시 선택은 유지되는지 확인합니다."""
    from src import config
    from src.ui.layout import create_app

    def _collect_labels(blocks) -> list[str]:
        labels: list[str] = []
        for comp in blocks.blocks.values():
            for attr in ("label", "value"):
                val = getattr(comp, attr, None)
                if isinstance(val, str):
                    labels.append(val)
        return labels

    monkeypatch.setattr(config, "DEMO_MODE", True)
    monkeypatch.setattr(config, "DEMO_ALLOW_AI_PATTERN", False)
    off_labels = _collect_labels(create_app())
    assert not any("패턴 · 그림 설명" in s for s in off_labels)
    assert any("예시 패턴 · 그림 적용" in s for s in off_labels)

    monkeypatch.setattr(config, "DEMO_ALLOW_AI_PATTERN", True)
    on_labels = _collect_labels(create_app())
    assert any("패턴 · 그림 설명" in s for s in on_labels)
    assert any("AI 패턴 · 그림 생성" in s for s in on_labels)
    assert any("예시 패턴 · 그림 적용" in s for s in on_labels)


def test_zerogpu_decorator_passthrough_without_spaces():
    """spaces가 미설치된 로컬 환경에서는 ZeroGPU 데코레이터가 함수를 그대로 통과시키는지 확인합니다."""
    def _sample(x: int) -> int:
        return x * 2

    wrapped = _zerogpu_pattern_decorator(_sample)
    assert wrapped(21) == 42


def test_zerogpu_preload_runs_outside_gpu_and_falls_back_on_error(monkeypatch):
    """ZeroGPU 조건에서만 시작 시 사전 로딩이 실행되고, 실패 시 예외 없이 예시 모드로 대체되는지 확인합니다."""
    from src import config
    from src.reels import background as reels_bg
    from src.ui.handlers import packaging_ai

    calls: list[bool] = []

    def _fake_loader(*, use_cpu_offload: bool = True):
        calls.append(use_cpu_offload)
        return object()

    monkeypatch.setattr(reels_bg, "get_sdxl_turbo_pipe", _fake_loader)
    monkeypatch.setattr(packaging_ai, "_ZEROGPU_PRELOAD_FAILED", False)

    # 1) 로컬 환경(DEMO_MODE=False): 사전 로딩을 건너뛰어 지연 로딩 경로를 유지합니다.
    monkeypatch.setattr(config, "DEMO_MODE", False)
    monkeypatch.setattr(config, "DEMO_ALLOW_AI_PATTERN", True)
    monkeypatch.setattr(packaging_ai, "_HAS_SPACES", True)
    assert packaging_ai.preload_zerogpu_sdxl_turbo() is False
    assert calls == []

    # 2) ZeroGPU 데모 활성 시: use_cpu_offload=False로 사전 로딩을 수행합니다.
    monkeypatch.setattr(config, "DEMO_MODE", True)
    assert packaging_ai.preload_zerogpu_sdxl_turbo() is True
    assert calls == [False]
    assert packaging_ai.can_use_demo_ai_pattern() is True

    # 3) 사전 로딩 실패 시: 앱이 죽지 않고 예시 패턴 전용 모드로 안전하게 대체됩니다.
    def _failing_loader(*, use_cpu_offload: bool = True):
        raise RuntimeError("hub download failed")

    monkeypatch.setattr(reels_bg, "get_sdxl_turbo_pipe", _failing_loader)
    assert packaging_ai.preload_zerogpu_sdxl_turbo() is False
    assert packaging_ai.can_use_demo_ai_pattern() is False
