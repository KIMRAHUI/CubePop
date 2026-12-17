"""탭 03에서 원본 자산을 선택하고 9:16 릴스 MP4를 생성합니다."""

from __future__ import annotations

import logging
import os
import time
from pathlib import Path
from typing import Optional

import gradio as gr

from ... import config
from ...config import EXPORT_DIR
from ...reels import generate_reels_mp4
from ...viewers import build_empty_reels_stage_html, build_reels_video_html
from ..components import status_error, status_ok
from ..guards import clamp_float, validate_reels_asset
from ..library import allocate_reels_export_path

logger = logging.getLogger("cubepop.ui.reels")

STAGE_HEIGHT = 636
EMPTY_STAGE_HEIGHT = 700


def on_generate_reels(
    uploaded_file_path: Optional[str],
    bg_preset: str,
    custom_bg_prompt: str,
    use_ai_bg: bool,
    brand_eyebrow: str,
    headline: str,
    subcopy: str,
    cta_text: str,
    duration_sec: float,
    progress=gr.Progress(track_tqdm=False),
):
    """선택한 이미지나 3D 모델로 릴스 영상을 만들고 미리보기와 다운로드 정보를 반환합니다."""
    chosen_path = str(uploaded_file_path) if uploaded_file_path and os.path.exists(str(uploaded_file_path)) else None
    _, asset_err = validate_reels_asset(chosen_path)
    if asset_err or not chosen_path:
        return (
            build_empty_reels_stage_html(EMPTY_STAGE_HEIGHT),
            gr.update(visible=False),
            status_error(asset_err or "먼저 01단계에서 3D 모델(.GLB) 또는 이미지를 업로드해 주세요."),
        )

    duration_sec = clamp_float(duration_sec, 3.0, 7.0, 5.0)

    stem = Path(chosen_path).stem
    out_mp4 = allocate_reels_export_path(stem)

    def _cb(msg: str):
        """영상 생성 단계 메시지를 Gradio 진행률 표시로 전달합니다."""
        if msg.startswith("1/3"):
            progress(0.20, desc="")
        elif msg.startswith("2/3"):
            progress(0.55, desc="")
        else:
            progress(0.80, desc="")

    try:
        mp4_path, _, stats = generate_reels_mp4(
            product_image_path=chosen_path,
            out_mp4_path=out_mp4,
            preset_name=bg_preset,
            custom_bg_prompt=custom_bg_prompt or "",
            use_ai_bg=False if config.DEMO_MODE else bool(use_ai_bg),
            brand_eyebrow=brand_eyebrow or "",
            headline=headline or "",
            subcopy=subcopy or "",
            cta_text=cta_text or "",
            duration_sec=float(duration_sec),
            fps=30,
            seed=42,
            progress_cb=_cb,
        )
        progress(1.0, desc="")
        return (
            build_reels_video_html(mp4_path, height=STAGE_HEIGHT),
            gr.update(value=mp4_path, label="9:16 릴스 홍보영상 (.MP4) 다운로드", visible=True),
            "",
        )
    except Exception as exc:
        logger.exception("Reels rendering failed")
        return (
            build_empty_reels_stage_html(EMPTY_STAGE_HEIGHT),
            gr.update(visible=False),
            status_error(str(exc), title="릴스 생성 오류"),
        )
