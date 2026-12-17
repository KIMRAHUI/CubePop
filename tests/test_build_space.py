"""Hugging Face Space 배포 번들 생성 스크립트(scripts/build_space.py) 테스트입니다."""

from __future__ import annotations

from pathlib import Path

from scripts.build_space import build_space_bundle


def test_build_space_bundle_includes_required_and_excludes_private(tmp_path: Path):
    """Space 번들에 필수 파일만 포함되고 제외 대상(spar3d, tests, docs, .env 등)이 빠지는지 확인합니다."""
    out = build_space_bundle(out_dir=tmp_path / "space")

    # 반드시 포함되어야 하는 파일/폴더
    required = [
        "app.py",
        "src/config.py",
        "assets/fonts/NotoSansKR-Variable.ttf",
        "assets/fonts/OFL.txt",
        "examples",
        "vendor/sf3d_repo",
        "LICENSE",
        "NOTICE",
        "requirements.txt",
        "README.md",
        ".gitattributes",
    ]
    for rel in required:
        assert (out / rel).exists(), f"Missing required Space bundle item: {rel}"

    # 반드시 제외되어야 하는 파일/폴더
    excluded = [
        "vendor/spar3d_repo",
        "tests",
        "docs",
        ".env",
        ".exports",
        ".venv",
        "uv.lock",
        "run.bat",
    ]
    for rel in excluded:
        assert not (out / rel).exists(), f"Excluded item leaked into Space bundle: {rel}"

    assert list(out.rglob("__pycache__")) == []

    req_txt = (out / "requirements.txt").read_text(encoding="utf-8")
    assert "torch==2.8.0" in req_txt
    assert "gradio==5.50.0" in req_txt
    assert "alpha_clip" not in req_txt

    readme_txt = (out / "README.md").read_text(encoding="utf-8")
    assert "sdk_version: 5.50.0" in readme_txt
    assert "CUBEPOP_DEMO=1" in readme_txt
    assert "Powered by Stability AI" in readme_txt
