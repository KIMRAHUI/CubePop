"""Hugging Face 무료 CPU Space에 업로드할 dist/space/ 번들을 생성합니다."""

from __future__ import annotations

import shutil
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = PROJECT_ROOT / "dist" / "space"

_IGNORE_NAMES = {
    "__pycache__",
    ".pytest_cache",
    ".git",
    ".DS_Store",
    "Thumbs.db",
}
_IGNORE_SUFFIXES = {".pyc", ".pyo"}

_GITATTRIBUTES_CONTENT = """*.npz filter=lfs diff=lfs merge=lfs -text
*.ttf filter=lfs diff=lfs merge=lfs -text
"""


def _ignore_filter(_src: str, names: list[str]) -> set[str]:
    """복사 시 캐시·컴파일 산출물을 제외합니다."""
    return {
        n
        for n in names
        if n in _IGNORE_NAMES or any(n.endswith(ext) for ext in _IGNORE_SUFFIXES)
    }


def _copy_path(src: Path, dst: Path) -> None:
    """파일 또는 디렉터리를 필터를 적용해 복사합니다."""
    if src.is_dir():
        shutil.copytree(src, dst, ignore=_ignore_filter, dirs_exist_ok=True)
    elif src.is_file():
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)


def build_space_bundle(
    project_root: Path = PROJECT_ROOT,
    out_dir: Path = DEFAULT_OUT_DIR,
) -> Path:
    """Space 배포에 필요한 파일만 모아 dist/space/ 디렉터리를 새로 생성합니다."""
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 필수 소스·자산·벤더(SF3D만)·라이선스 복사
    include_items = [
        ("app.py", "app.py"),
        ("src", "src"),
        ("assets", "assets"),
        ("vendor/sf3d_repo", "vendor/sf3d_repo"),
        ("LICENSE", "LICENSE"),
        ("NOTICE", "NOTICE"),
        ("space/requirements.txt", "requirements.txt"),
        ("space/README.md", "README.md"),
    ]
    for rel_src, rel_dst in include_items:
        src = project_root / rel_src
        if not src.exists():
            raise FileNotFoundError(f"필수 Space 번들 항목이 없습니다: {src}")
        _copy_path(src, out_dir / rel_dst)

    # examples/ 폴더는 비어 있더라도 항상 포함
    examples_src = project_root / "examples"
    examples_dst = out_dir / "examples"
    if examples_src.exists() and examples_src.is_dir():
        _copy_path(examples_src, examples_dst)
    else:
        examples_dst.mkdir(parents=True, exist_ok=True)

    # git push로 올릴 경우 10MB 초과 파일 보호용 .gitattributes 생성
    (out_dir / ".gitattributes").write_text(_GITATTRIBUTES_CONTENT, encoding="utf-8")
    return out_dir


def main() -> None:
    """dist/space/ 번들을 생성하고 결과 요약을 출력합니다."""
    out_dir = build_space_bundle()
    files = [p for p in out_dir.rglob("*") if p.is_file()]
    total_mb = sum(p.stat().st_size for p in files) / (1024 * 1024)
    large_files = [
        (p.relative_to(out_dir), p.stat().st_size / (1024 * 1024))
        for p in files
        if p.stat().st_size >= 10 * 1024 * 1024
    ]

    print(f"[build_space] 완료: {out_dir} ({len(files)}개 파일, 총 {total_mb:.1f} MB)")
    if large_files:
        print("[build_space] 10MB 이상 파일 (hf upload CLI로 업로드 권장):")
        for rel, size_mb in large_files:
            print(f"  - {rel} ({size_mb:.1f} MB)")


if __name__ == "__main__":
    main()
