"""CubePop의 3D 조형, 패키징 및 릴스 제작 스튜디오를 실행합니다.

실행 진입점입니다. Hugging Face나 PyTorch를 불러오기 전에 ``src.config``에서
환경을 초기화하고, 사용자 인터페이스는 ``src/ui``에서 구성합니다.
"""

from __future__ import annotations

import logging
import os

from src.config import EXPORT_DIR, ensure_export_dirs  # noqa: I001  (환경 설정이 먼저 실행되어야 합니다)
from src.ui import create_app

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def resolve_server_binding() -> tuple[str, int]:
    """GRADIO_SERVER_NAME/PORT 환경 변수가 있으면 사용하고, 없으면 로컬 기본값을 반환합니다."""
    server_name = os.environ.get("GRADIO_SERVER_NAME", "").strip() or "127.0.0.1"
    raw_port = os.environ.get("GRADIO_SERVER_PORT", "").strip()
    try:
        server_port = int(raw_port) if raw_port else 7860
    except ValueError:
        server_port = 7860
    return server_name, server_port


def main() -> None:
    """필요한 내보내기 폴더를 준비하고 Gradio 애플리케이션을 실행합니다."""
    ensure_export_dirs()
    server_name, server_port = resolve_server_binding()
    app = create_app()
    app.launch(
        server_name=server_name,
        server_port=server_port,
        allowed_paths=[str(EXPORT_DIR)],
        pwa=True,
        ssr_mode=False,
    )


if __name__ == "__main__":
    main()
