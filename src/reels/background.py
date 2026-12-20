"""9:16 스튜디오 배경을 로컬 SDXL-Turbo(GPU) 또는 즉시 생성되는 절차적 배경으로 준비합니다."""

from __future__ import annotations

import gc
import logging
import threading
from typing import Callable, Optional, Tuple

import numpy as np
import torch
from PIL import Image, ImageDraw, ImageFilter

from .presets import REELS_BG_PRESETS

logger = logging.getLogger("cubepop.reels")

_SDXL_TURBO_PIPE = None
# 릴스 배경과 패키지 패턴 생성이 공유 파이프라인(특히 circular padding 전환)을 동시에 건드리지 않도록 직렬화합니다.
SDXL_TURBO_LOCK = threading.Lock()


def offload_sdxl_to_cpu() -> None:
    """SDXL-Turbo 파이프라인의 GPU 메모리를 정리하고 사용하지 않는 CUDA 캐시를 해제합니다."""
    if _SDXL_TURBO_PIPE is not None:
        try:
            if not getattr(_SDXL_TURBO_PIPE, "_cpu_offload_enabled", False):
                _SDXL_TURBO_PIPE.to("cpu")
        except Exception as exc:
            logger.warning("SDXL-Turbo offload to CPU failed: %s", exc)
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def offload_3d_engines() -> None:
    """8GB GPU에서 SDXL-Turbo 실행 전에 3D 엔진(SF3D·SPAR3D)의 VRAM을 해제합니다."""
    try:
        from ..sf3d_engine import offload_sf3d_to_cpu

        offload_sf3d_to_cpu()
    except Exception as exc:
        logger.warning("Could not offload SF3D before SDXL-Turbo: %s", exc)
    try:
        from ..spar3d_engine import offload_spar3d_to_cpu

        offload_spar3d_to_cpu()
    except Exception as exc:
        logger.warning("Could not offload SPAR3D before SDXL-Turbo: %s", exc)


def get_sdxl_turbo_pipe(*, use_cpu_offload: bool = True):
    """릴스 배경과 패키지 패턴 생성이 공유하는 SDXL-Turbo 파이프라인을 반환합니다.

    ``use_cpu_offload=False``(ZeroGPU 경로)에서는 ``enable_model_cpu_offload()``를 생략하고
    호출 측의 ``@spaces.GPU`` 함수 안에서 ``pipe.to("cuda")``로 올려 공식 방식으로 실행합니다.
    """
    return _get_sdxl_turbo_pipe(use_cpu_offload=use_cpu_offload)


def _get_sdxl_turbo_pipe(*, use_cpu_offload: bool = True):
    """SDXL-Turbo 파이프라인을 필요할 때 한 번만 불러와 재사용합니다."""
    global _SDXL_TURBO_PIPE
    if _SDXL_TURBO_PIPE is not None:
        return _SDXL_TURBO_PIPE

    from diffusers import StableDiffusionXLPipeline

    pipe = StableDiffusionXLPipeline.from_pretrained(
        "stabilityai/sdxl-turbo",
        torch_dtype=torch.float16,
        variant="fp16",
    )
    try:
        pipe.vae.enable_slicing()
        pipe.enable_attention_slicing("auto")
    except Exception as exc:
        logger.warning("SDXL-Turbo memory slicing unavailable: %s", exc)

    pipe._cpu_offload_enabled = False
    if use_cpu_offload and torch.cuda.is_available():
        try:
            pipe.enable_model_cpu_offload()
            pipe._cpu_offload_enabled = True
        except Exception as exc:
            logger.warning("enable_model_cpu_offload unavailable (%s); falling back to CUDA", exc)
    _SDXL_TURBO_PIPE = pipe
    return _SDXL_TURBO_PIPE


def _make_procedural_luxury_bg(
    width: int,
    height: int,
    top_hex: str = "#F5EFE6",
    bot_hex: str = "#E5D8C5",
) -> Image.Image:
    """고급스러운 에디토리얼 그라데이션과 부드러운 스튜디오 보케 및 수평선을 즉시 생성합니다."""
    def _hex_to_rgb(h: str) -> Tuple[int, int, int]:
        """HEX 색상 문자열을 RGB 튜플로 변환합니다."""
        h = h.lstrip("#")
        return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)

    c1 = np.array(_hex_to_rgb(top_hex), dtype=np.float32)
    c2 = np.array(_hex_to_rgb(bot_hex), dtype=np.float32)

    yy = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None]
    grad = c1 * (1.0 - yy) + c2 * yy
    img_arr = np.broadcast_to(grad[:, None, :], (height, width, 3)).copy()

    # 상단 중앙의 부드러운 원형 스포트라이트
    xs = np.linspace(-1.0, 1.0, width, dtype=np.float32)[None, :]
    ys = np.linspace(-1.0, 1.0, height, dtype=np.float32)[:, None]
    spot = np.exp(-((xs * 1.15) ** 2 + ((ys + 0.15) * 1.35) ** 2) * 1.8)
    img_arr = np.clip(img_arr + spot[:, :, None] * 26.0, 0, 255).astype(np.uint8)

    bg = Image.fromarray(img_arr, mode="RGB")
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # 은은한 샴페인 골드 스튜디오 보케 원형
    rng = np.random.default_rng(42)
    for _ in range(14):
        bx = int(rng.integers(0, width))
        by = int(rng.integers(int(height * 0.08), int(height * 0.72)))
        br = int(rng.integers(28, 110))
        alpha = int(rng.integers(14, 34))
        draw.ellipse((bx - br, by - br, bx + br, by + br), fill=(255, 246, 224, alpha))

    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=18))
    bg = Image.alpha_composite(bg.convert("RGBA"), overlay).convert("RGB")
    return bg


def generate_reels_background(
    preset_name: str,
    custom_prompt: str = "",
    use_ai_bg: bool = True,
    width: int = 720,
    height: int = 1280,
    seed: int = 42,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Image.Image:
    """로컬 RTX SDXL-Turbo 또는 즉시 생성되는 절차적 배경으로 9:16 스튜디오 배경을 생성합니다."""
    preset_prompt, top_hex, bot_hex = REELS_BG_PRESETS.get(
        preset_name,
        next(iter(REELS_BG_PRESETS.values())),
    )
    if not use_ai_bg or not torch.cuda.is_available():
        return _make_procedural_luxury_bg(width, height, top_hex, bot_hex)

    # 8GB RTX에서 SDXL-Turbo를 불러오기 전에 SF3D·SPAR3D VRAM을 확보합니다.
    offload_3d_engines()

    if progress_cb:
        progress_cb("1/3 · 로컬 RTX AI(SDXL-Turbo)로 9:16 스튜디오 배경을 생성하고 있습니다...")

    prompt = (custom_prompt.strip() + ", " + preset_prompt) if custom_prompt.strip() else preset_prompt
    with SDXL_TURBO_LOCK:
        pipe = _get_sdxl_turbo_pipe()
        use_offload = getattr(pipe, "_cpu_offload_enabled", False)
        if not use_offload:
            pipe.to("cuda")
        gen = torch.Generator(device="cpu" if use_offload else "cuda").manual_seed(int(seed))

        with torch.no_grad():
            bg = pipe(
                prompt=prompt,
                num_inference_steps=4,
                guidance_scale=0.0,
                width=576,
                height=1024,
                generator=gen,
            ).images[0].convert("RGB")

        if not use_offload:
            pipe.to("cpu")
        gc.collect()
        torch.cuda.empty_cache()

    return bg.resize((width, height), Image.Resampling.LANCZOS)
