"""탭 03 스테이지용 빈 9:16 영역과 인라인 MP4 재생기를 제공합니다."""

from __future__ import annotations

import base64
from pathlib import Path

from .templates import render_file


def build_empty_reels_stage_html(height: int = 700) -> str:
    """9:16 릴스 영상을 만들기 전의 안내형 빈 스테이지를 반환합니다."""
    return render_file(
        "empty_stage.html",
        height=height,
        top_left="ATELIER STAGE · 9:16",
        top_right="EDITION N°03",
        title="REELS STUDIO STAGE",
        body_html=(
            "좌측에서 3D 모델이나 이미지를 업로드하고<br/>"
            '<strong style="color:#111111;font-weight:500;">9:16 릴스 홍보영상(MP4) 만들기</strong>를 누르면<br/>'
            "이곳에서 바로 감상하고 다운로드할 수 있습니다."
        ),
        bot_left="9:16 VERTICAL REELS",
        bot_right="MP4 DOWNLOAD",
    )


def build_reels_video_html(mp4_path: str, height: int = 640) -> str:
    """MP4를 Base64로 인라인하여 정적 파일 경로 없이 재생할 수 있게 합니다."""
    raw = Path(mp4_path).read_bytes()
    b64 = base64.b64encode(raw).decode("ascii")
    return f"""
    <div style="height:{height}px; width:100%; background:#141311; border:1px solid #E5E1D8;
                display:flex; align-items:center; justify-content:center; overflow:hidden; box-sizing:border-box;">
      <video controls autoplay loop muted playsinline
             style="height:100%; max-height:{height - 16}px; width:auto; max-width:100%; display:block; box-shadow:0 12px 36px rgba(0,0,0,0.45);">
        <source src="data:video/mp4;base64,{b64}" type="video/mp4" />
      </video>
    </div>
    """
