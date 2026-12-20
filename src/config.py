"""프로젝트 경로와 실행 환경을 한 번 설정합니다.

Hugging Face나 PyTorch 라이브러리보다 먼저 불러와 캐시 경로, ``.env``의 환경 변수,
프록시 예외를 먼저 설정합니다. 설정은 최초 가져오기 때 실행되고 이후에는 반복하지 않습니다.
"""

from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
HF_CACHE_DIR = PROJECT_ROOT / ".hf_cache"
EXPORT_DIR = PROJECT_ROOT / ".exports"
LIBRARY_DIR = EXPORT_DIR / "library"
SF3D_DIR = PROJECT_ROOT / "vendor" / "sf3d_repo"
SPAR3D_DIR = PROJECT_ROOT / "vendor" / "spar3d_repo"
EXAMPLES_DIR = PROJECT_ROOT / "examples"
ENV_FILE = PROJECT_ROOT / ".env"

DEMO_MODE = os.environ.get("CUBEPOP_DEMO") == "1"
DEMO_ALLOW_CPU_GEN = os.environ.get("CUBEPOP_DEMO_ALLOW_CPU_GEN") == "1"
DEMO_ALLOW_AI_PATTERN = os.environ.get("CUBEPOP_DEMO_ALLOW_AI_PATTERN") == "1"

_LOCAL_HOSTS = ("localhost", "127.0.0.1")


def load_env_file(path: Path = ENV_FILE) -> None:
    """.env 파일의 ``KEY=VALUE`` 항목을 읽어 기존 환경 변수를 덮어쓰지 않고 설정합니다."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip().strip('"').strip("'")
        if key and value:
            os.environ.setdefault(key, value)


def _ensure_local_no_proxy() -> None:
    """Gradio의 로컬 호스트 상태 확인 요청이 HTTP 프록시를 거치지 않도록 설정합니다."""
    for var in ("NO_PROXY", "no_proxy"):
        parts = [p.strip() for p in os.environ.get(var, "").split(",") if p.strip()]
        for host in _LOCAL_HOSTS:
            if host not in parts:
                parts.append(host)
        os.environ[var] = ",".join(parts)


def bootstrap_environment() -> None:
    """캐시 위치, CUDA 메모리 설정, .env 값과 로컬 프록시 예외를 초기화합니다."""
    os.environ.setdefault("HF_HOME", str(HF_CACHE_DIR))
    os.environ["HF_HUB_DISABLE_XET"] = "1"
    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")
    load_env_file()
    _ensure_local_no_proxy()


def ensure_export_dirs() -> None:
    """내보낸 파일을 저장할 라이브러리 디렉터리를 생성합니다."""
    LIBRARY_DIR.mkdir(parents=True, exist_ok=True)


bootstrap_environment()
