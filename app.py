"""CubePop의 3D 조형, 패키징 및 릴스 제작 스튜디오를 실행합니다.

실행 진입점입니다. Hugging Face나 PyTorch를 불러오기 전에 ``src.config``에서
환경을 초기화하고, 사용자 인터페이스는 ``src/ui``에서 구성합니다.
"""

from __future__ import annotations

import logging

from src.config import EXPORT_DIR, ensure_export_dirs  # noqa: I001  (환경 설정이 먼저 실행되어야 합니다)
from src.ui import create_app

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def main() -> None:
    """필요한 내보내기 폴더를 준비하고 Gradio 애플리케이션을 실행합니다."""
    ensure_export_dirs()
    app = create_app()
    app.launch(
        server_name="127.0.0.1",
        server_port=7860,
        allowed_paths=[str(EXPORT_DIR)],
        pwa=True,
    )


if __name__ == "__main__":
    main()
