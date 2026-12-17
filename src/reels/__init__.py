"""03 · Reels Studio — 9:16 인스타그램 릴스 홍보 영상 생성기.

처리 과정:
  1. SDXL-Turbo 기반 로컬 RTX AI 배경(4단계, fp16, CPU 오프로드) 또는 즉시 생성되는 에디토리얼 배경
  2. 깔끔한 제품·피규어 누끼(rembg CPU) 또는 360° GLB 턴테이블과 바닥 그림자
  3. Pillow를 활용한 한글 에디토리얼 타이포그래피 배너(Windows 맑은 고딕 Bold/Regular)
  4. Ken Burns 줌, 부유 효과, 텍스트 순차 페이드인 등이 적용된 9:16 H.264 MP4(720x1280, 30fps)
"""

from .background import generate_reels_background, offload_sdxl_to_cpu
from .composer import generate_reels_mp4
from .presets import REELS_BG_PRESETS

__all__ = [
    "REELS_BG_PRESETS",
    "generate_reels_background",
    "generate_reels_mp4",
    "offload_sdxl_to_cpu",
]
