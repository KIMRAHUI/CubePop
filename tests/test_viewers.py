"""HTML · Three.js · model-viewer 뷰어 생성 함수(src/viewers/) 단위 테스트입니다."""

from __future__ import annotations

import numpy as np
import pytest

from src.viewers import (
    build_empty_reels_stage_html,
    build_empty_sculpture_stage_html,
    build_glb_viewer_html,
    build_package_mockup_html,
    build_pointcloud_editor_html,
)


def test_empty_stages_share_unified_editorial_template():
    """탭 1 · 탭 3 빈 스테이지가 공통 템플릿을 쓰고, 불필요한 기술 문구가 빠졌는지 확인합니다."""
    s1 = build_empty_sculpture_stage_html(height=700)
    s3 = build_empty_reels_stage_html(height=700)

    assert "3D SCULPTURE GALLERY" in s1
    assert "EDITION N°01" in s1
    assert "LOCAL RTX" not in s1

    assert "REELS STUDIO STAGE" in s3
    assert "EDITION N°03" in s3
    assert "720×1280" not in s3


def test_glb_viewer_html_tone_mapping_and_safe_sandbox():
    """GLB 뷰어에 톤매핑 · 노출 값이 반영되고, iframe에 allow-same-origin이 없는지 확인합니다."""
    html = build_glb_viewer_html(b"glTF\x02\x00\x00\x00", exposure=0.85, tone_mapping="neutral", height=642)
    assert "tone-mapping=&quot;neutral&quot;" in html
    assert "exposure=&quot;0.85&quot;" in html
    assert 'sandbox="allow-scripts allow-downloads"' in html
    assert "allow-same-origin" not in html


def test_pointcloud_editor_html_contains_three_and_bridge():
    """점 구름 편집기 HTML에 three.js, 재생성 메시지 연결, 스포이드 버튼이 들어 있는지 확인합니다."""
    pts = np.random.default_rng(0).uniform(-0.5, 0.5, size=(64, 6)).astype(np.float32)
    pts[:, 3:6] = np.clip(pts[:, 3:6] + 0.5, 0.0, 1.0)
    html = build_pointcloud_editor_html(pts, height=642)
    assert "three@0.164.1" in html
    assert "cubepop-pc-regen" in html
    assert "btn-eyedropper" in html


@pytest.mark.parametrize("product_type", ["perfume", "spray", "box", "tin", "cup", "bag"])
def test_package_mockup_html_all_six_silhouettes(product_type: str):
    """패키지 6종 모두 목업 HTML이 만들어지고, 설정값과 크기 감지 코드가 포함되는지 확인합니다."""
    html = build_package_mockup_html({"product_type": product_type, "base_color": "#FAF8F5"}, height=698)
    assert "three@0.164.1" in html
    assert f"&quot;product_type&quot;: &quot;{product_type}&quot;" in html
    assert "ResizeObserver" in html
