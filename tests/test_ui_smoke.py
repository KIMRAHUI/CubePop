"""Gradio 앱 조립과 패키징 핸들러 입력 규칙에 대한 스모크 테스트입니다."""

from __future__ import annotations

import inspect
from pathlib import Path

import gradio as gr

from src.ui import create_app
from src.ui.handlers.packaging import DEFAULT_MOCKUP_KWARGS, build_mockup_view


def test_default_mockup_kwargs_matches_handler_signature():
    """패키징 기본값 사전의 키가 build_mockup_view 인자와 정확히 일치하는지 확인합니다."""
    sig_params = set(inspect.signature(build_mockup_view).parameters)
    assert sig_params == set(DEFAULT_MOCKUP_KWARGS)


def test_build_mockup_view_handles_corrupt_image_without_crashing(tmp_path: Path):
    """손상된 아트워크 이미지를 넣어도 오류 없이 목업 iframe을 만드는지 확인합니다."""
    bad = tmp_path / "broken.png"
    bad.write_bytes(b"corrupt")
    kwargs = dict(DEFAULT_MOCKUP_KWARGS, mockup_img_path=str(bad))
    html = build_mockup_view(**kwargs)
    assert "<iframe" in html


def test_create_app_builds_gradio_blocks():
    """전체 앱이 오류 없이 Gradio Blocks로 조립되는지 확인합니다."""
    demo = create_app()
    assert isinstance(demo, gr.Blocks)


def test_concurrent_exports_do_not_overwrite_and_ttl_prunes_old(tmp_path: Path, monkeypatch):
    """동시 생성 파일은 서로 덮어쓰지 않고, 1시간이 지난 파일만 정리되는지 확인합니다."""
    import os
    import time

    from src.ui import library

    monkeypatch.setattr(library, "EXPORT_DIR", tmp_path)

    # 2시간 전에 만들어져 만료된 내보내기 파일을 흉내 냅니다
    expired = tmp_path / "old_deadbeef1234.glb"
    expired.write_bytes(b"old")
    old_ts = time.time() - 7200
    os.utime(expired, (old_ts, old_ts))

    p1 = Path(library.save_glb_export(b"user-a-glb", "shiba"))
    p2 = Path(library.save_glb_export(b"user-b-glb", "shiba"))

    assert not expired.exists(), "Expired >1h export should be pruned"
    assert p1 != p2, "Concurrent users must receive distinct random filenames"
    assert p1.exists() and p2.exists(), "New export must not delete another active user's export"
    assert p1.read_bytes() == b"user-a-glb"
    assert p2.read_bytes() == b"user-b-glb"


def test_resolve_server_binding_env_override(monkeypatch):
    """GRADIO_SERVER_NAME/PORT 환경 변수가 있을 때 우선 적용되는지 확인합니다."""
    import app as entry

    monkeypatch.delenv("GRADIO_SERVER_NAME", raising=False)
    monkeypatch.delenv("GRADIO_SERVER_PORT", raising=False)
    assert entry.resolve_server_binding() == ("127.0.0.1", 7860)

    monkeypatch.setenv("GRADIO_SERVER_NAME", "0.0.0.0")
    monkeypatch.setenv("GRADIO_SERVER_PORT", "7861")
    assert entry.resolve_server_binding() == ("0.0.0.0", 7861)
