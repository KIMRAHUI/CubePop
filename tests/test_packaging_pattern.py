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
    circular_conv2d_padding,
    extract_palette_color_prompt,
    list_demo_patterns,
    translate_pattern_prompt,
)
from src.reels.background import SDXL_TURBO_LOCK
from src.ui.handlers.packaging import (
    DEFAULT_MOCKUP_KWARGS,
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
    """한국어 패턴 설명이 반복 패턴/한 장 그림 모드에 맞는 영문 프롬프트로 변환되는지 확인합니다."""
    p_tile = translate_pattern_prompt("파스텔 별무늬", mode="tile", color_hint="warm cream color palette")
    assert "soft pastel" in p_tile
    assert "star motif pattern" in p_tile
    assert "seamless repeating tileable" in p_tile
    assert "warm cream color palette" in p_tile

    p_single = translate_pattern_prompt("레트로 체크", mode="single")
    assert "retro vintage" in p_single
    assert "gingham plaid check" in p_single
    assert "package front illustration" in p_single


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
    assert len(result) == 9
    modal_html = result[-1]
    assert "maison-modal-backdrop" in modal_html
    assert "프롬프트를 입력해주세요" in modal_html
