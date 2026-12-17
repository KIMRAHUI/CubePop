"""사용자 입력 방어 로직(src/ui/guards.py) 단위 테스트입니다."""

from __future__ import annotations

import io
from pathlib import Path

from PIL import Image

from src.ui.guards import (
    clamp_float,
    safe_remove_white_background,
    sanitize_hex_color,
    validate_image_file,
    validate_reels_asset,
)


def _save_test_image(path: Path, size=(64, 64), mode="RGB", color=(240, 220, 190)) -> Path:
    """지정한 크기·색상 모드로 테스트용 단색 이미지를 저장하고 경로를 반환합니다."""
    img = Image.new(mode, size, color=color)
    img.save(path)
    return path


def test_validate_image_file_valid_and_cmyk(tmp_path: Path):
    """정상 이미지는 통과하고, CMYK 이미지는 RGBA PNG로 정규화되는지 확인합니다."""
    rgb_path = _save_test_image(tmp_path / "valid.png")
    raw, err = validate_image_file(str(rgb_path))
    assert err is None
    assert raw is not None and len(raw) > 0

    cmyk_path = _save_test_image(tmp_path / "cmyk.jpg", mode="CMYK", color=(0, 10, 20, 0))
    cmyk_raw, cmyk_err = validate_image_file(str(cmyk_path))
    assert cmyk_err is None
    with Image.open(io.BytesIO(cmyk_raw)) as normalized:
        assert normalized.mode == "RGBA"


def test_validate_image_file_rejects_broken_empty_tiny_and_missing(tmp_path: Path):
    """빈 값 · 없는 파일 · 0바이트 · 손상 · 너무 작은 이미지를 모두 거부하는지 확인합니다."""
    assert validate_image_file(None) == (None, None)

    raw, err = validate_image_file(str(tmp_path / "missing.png"))
    assert raw is None and err

    empty = tmp_path / "empty.png"
    empty.write_bytes(b"")
    assert validate_image_file(str(empty))[1] is not None

    corrupt = tmp_path / "corrupt.png"
    corrupt.write_bytes(b"not-an-image-at-all")
    assert validate_image_file(str(corrupt))[1] is not None

    tiny = _save_test_image(tmp_path / "tiny.png", size=(8, 8))
    assert validate_image_file(str(tiny))[1] is not None


def test_validate_reels_asset_glb_and_invalid(tmp_path: Path):
    """glTF 헤더가 있는 GLB는 통과하고, 헤더가 깨진 GLB와 지원하지 않는 형식은 거부하는지 확인합니다."""
    good_glb = tmp_path / "figurine.glb"
    good_glb.write_bytes(b"glTF\x02\x00\x00\x00" + b"\x00" * 32)
    kind, err = validate_reels_asset(str(good_glb))
    assert kind == "glb" and err is None

    bad_glb = tmp_path / "broken.glb"
    bad_glb.write_bytes(b"FAKEHEADER")
    assert validate_reels_asset(str(bad_glb))[1] is not None

    unsupported = tmp_path / "notes.txt"
    unsupported.write_text("hello", encoding="utf-8")
    assert validate_reels_asset(str(unsupported))[1] is not None


def test_safe_helpers():
    """색상 코드 정리 · 숫자 범위 제한 · 흰 배경 제거 도우미가 잘못된 입력에도 안전한 값을 돌려주는지 확인합니다."""
    assert sanitize_hex_color("#3B2B21") == "#3B2B21"
    assert sanitize_hex_color("not-a-hex", fallback="#FAF8F5") == "#FAF8F5"
    assert clamp_float("nan", 0.0, 1.0, 0.5) == 0.5
    assert clamp_float(9.5, 3.0, 7.0, 5.0) == 7.0
    assert clamp_float(-2.0, 3.0, 7.0, 5.0) == 3.0
    assert safe_remove_white_background(b"corrupt-bytes") == b"corrupt-bytes"
