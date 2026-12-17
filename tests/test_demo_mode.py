"""데모 모드(CUBEPOP_DEMO=1) 동작과 예시 갤러리 로더를 검증하는 단위 테스트입니다."""

from __future__ import annotations

import io
from pathlib import Path

import gradio as gr
import trimesh
from PIL import Image

from src import config
from src.ui import create_app, examples
from src.ui.handlers.sculpture import load_example_sculpture


def test_list_example_assets_empty_dir_returns_empty(tmp_path: Path):
    """examples 폴더가 비어 있어도 오류 없이 빈 목록을 반환하는지 확인합니다."""
    assert examples.list_example_assets(tmp_path) == []


def test_demo_mode_builds_cleanly_with_empty_examples(tmp_path: Path, monkeypatch):
    """데모 모드에서 examples 폴더가 비어 있어도 앱이 죽지 않고 정상 조립되는지 확인합니다."""
    monkeypatch.setattr(config, "DEMO_MODE", True)
    monkeypatch.setattr(config, "DEMO_ALLOW_CPU_GEN", False)
    monkeypatch.setattr(examples, "EXAMPLES_DIR", tmp_path)

    demo = create_app()
    assert isinstance(demo, gr.Blocks)


def test_load_example_sculpture_renders_glb_and_download(tmp_path: Path, monkeypatch):
    """예시 갤러리 항목을 선택하면 GLB 뷰어와 다운로드 버튼이 정상 반환되는지 확인합니다."""
    mesh = trimesh.creation.icosphere(subdivisions=1, radius=0.6)
    glb_buf = io.BytesIO()
    mesh.export(glb_buf, file_type="glb")

    (tmp_path / "shiba_mascot.glb").write_bytes(glb_buf.getvalue())
    Image.new("RGB", (64, 64), (240, 224, 198)).save(tmp_path / "shiba_mascot.png")

    monkeypatch.setattr(examples, "EXAMPLES_DIR", tmp_path)
    from src.ui import library

    monkeypatch.setattr(library, "EXPORT_DIR", tmp_path / "out")
    (tmp_path / "out").mkdir()

    raw_glb, name, palette, viewer_html, dl_update, status = load_example_sculpture(
        0,
        shadow_lift=0.0,
        surface_finish="아트토이 PVC (피규어 추천 · 입체 광택)",
        exposure=0.85,
        auto_rotate=True,
        bg_preset="갤러리 아이보리",
        add_display_base=True,
        harmonize_backside=True,
        color_snap=True,
    )
    assert raw_glb is not None and len(raw_glb) > 0
    assert name == "shiba_mascot"
    assert palette is None
    assert "<iframe" in viewer_html and "model-viewer" in viewer_html
    assert dl_update["visible"] is True
    assert status == ""
