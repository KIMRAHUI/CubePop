"""SDXL-Turbo를 재활용해 패키지용 이음새 없는 반복 패턴(타일)과 한 장 그림을 생성합니다."""

from __future__ import annotations

import gc
import io
import logging
import time
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Iterator, Optional

import cv2
import numpy as np
import torch
from PIL import Image, ImageOps

from ..config import EXAMPLES_DIR
from ..mesh_polish import extract_palette_lab

logger = logging.getLogger("cubepop.packaging.pattern")

PATTERNS_DIR = EXAMPLES_DIR / "patterns"

# 데모 모드(CUBEPOP_DEMO=1)에서 미리 생성해 둔 오리지널 예시 패턴 목록
# (표시 라벨, 파일명, 모드: "tile" | "single")
DEMO_PATTERN_PRESETS: list[tuple[str, str, str]] = [
    ("파스텔 핑크·라벤더 별무늬 (반복 패턴)", "pastel_stars_tile.png", "tile"),
    ("민트·화이트 깅엄 체크 (반복 패턴)", "retro_check_tile.png", "tile"),
    ("딥 네이비 골드 보태니컬 (반복 패턴)", "botanical_gold_tile.png", "tile"),
    ("파스텔 노을 구름 일러스트 (한 장 그림)", "dreamy_clouds_single.png", "single"),
]

# 자주 쓰이는 한국어 패턴·분위기 표현을 SDXL-Turbo가 잘 이해하는 영문 키워드로 변환합니다.
_KO_TO_EN_TERMS: list[tuple[str, str]] = [
    ("별무늬", "star motif pattern"),
    ("별", "stars"),
    ("파스텔", "soft pastel"),
    ("레트로", "retro vintage"),
    ("체크", "gingham plaid check"),
    ("줄무늬", "clean stripes"),
    ("스트라이프", "clean stripes"),
    ("도트", "polka dots"),
    ("땡땡이", "polka dots"),
    ("꽃무늬", "floral botanical"),
    ("꽃", "delicate flowers"),
    ("보태니컬", "botanical leaves"),
    ("나뭇잎", "botanical leaves"),
    ("구름", "soft dreamy clouds"),
    ("물결", "gentle ocean waves"),
    ("대리석", "luxury marble texture"),
    ("하트", "minimal hearts"),
    ("리본", "silk ribbons"),
    ("과일", "fresh citrus fruit"),
    ("레몬", "yellow lemons"),
    ("딸기", "cute strawberries"),
    ("체리", "cherries"),
    ("크림", "warm cream"),
    ("베이지", "soft beige"),
    ("골드", "champagne gold"),
    ("금박", "gold foil accents"),
    ("민트", "pastel mint"),
    ("핑크", "soft rose pink"),
    ("블루", "sky blue"),
    ("라벤더", "soft lavender"),
    ("그린", "sage green"),
    ("블랙", "deep charcoal"),
    ("화이트", "ivory white"),
    ("빈티지", "vintage editorial"),
    ("미니멀", "minimalist luxury"),
    ("수채화", "watercolor illustration"),
    ("일러스트", "editorial illustration"),
    ("크리스마스", "festive Christmas holiday"),
    ("겨울", "winter holiday"),
    ("눈송이", "delicate snowflakes"),
    ("눈꽃", "delicate snowflakes"),
    ("트리", "pine Christmas trees"),
    ("리스", "holly wreaths"),
    ("레드", "festive crimson red"),
    ("빨강", "festive crimson red"),
    ("초록", "deep forest green"),
]

# OpenCV Lab(0..255) 기준 대표 색상 이름 매핑 테이블 (2단계 팔레트 추출용)
_REF_COLORS_RGB: list[tuple[str, tuple[int, int, int]]] = [
    ("ivory white", (248, 245, 238)),
    ("warm cream", (238, 224, 200)),
    ("soft beige", (212, 189, 158)),
    ("espresso brown", (78, 56, 44)),
    ("charcoal black", (34, 32, 30)),
    ("warm gray", (158, 152, 146)),
    ("pastel pink", (236, 188, 194)),
    ("coral peach", (238, 162, 134)),
    ("crimson red", (196, 56, 62)),
    ("butter yellow", (242, 214, 118)),
    ("champagne gold", (198, 168, 108)),
    ("sage green", (164, 184, 156)),
    ("mint green", (168, 218, 198)),
    ("forest green", (64, 112, 82)),
    ("sky blue", (156, 196, 232)),
    ("navy blue", (44, 66, 110)),
    ("soft lavender", (192, 174, 222)),
]


@dataclass(frozen=True)
class DemoPatternItem:
    """데모 모드에서 선택 가능한 미리 생성된 예시 패턴 정보입니다."""

    label: str
    path: Path
    mode: str


def list_demo_patterns(patterns_dir: Optional[Path] = None) -> list[DemoPatternItem]:
    """examples/patterns/ 폴더에 실제로 존재하는 데모 예시 패턴 목록을 반환합니다."""
    root = patterns_dir or PATTERNS_DIR
    items: list[DemoPatternItem] = []
    for label, filename, mode in DEMO_PATTERN_PRESETS:
        p = root / filename
        if p.exists() and p.is_file():
            items.append(DemoPatternItem(label=label, path=p, mode=mode))
    return items


@contextmanager
def circular_conv2d_padding(modules: Iterable[torch.nn.Module]) -> Iterator[int]:
    """대상 모듈의 모든 Conv2d padding_mode를 circular로 전환하고 종료 시 원복합니다.

    반복 패턴 생성 중 예외가 발생하더라도 원래 padding_mode를 반드시 되돌려
    릴스 배경 생성 등 다른 추론 경로에 영향을 주지 않도록 보장합니다.
    """
    saved: list[tuple[torch.nn.Conv2d, str]] = []
    for root in modules:
        if root is None:
            continue
        for layer in root.modules():
            if isinstance(layer, torch.nn.Conv2d):
                saved.append((layer, layer.padding_mode))
                layer.padding_mode = "circular"
    try:
        yield len(saved)
    finally:
        for layer, orig_mode in saved:
            layer.padding_mode = orig_mode


def _lab_to_color_name(lab_triplet: list[float]) -> str:
    """OpenCV 8비트 Lab 색상을 가장 가까운 영문 색상 이름으로 변환합니다."""
    ref_rgb = np.array([rgb for _, rgb in _REF_COLORS_RGB], dtype=np.uint8).reshape(-1, 1, 3)
    ref_lab = cv2.cvtColor(ref_rgb, cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)
    target = np.asarray(lab_triplet, dtype=np.float32)
    dists = np.linalg.norm(ref_lab - target, axis=1)
    return _REF_COLORS_RGB[int(np.argmin(dists))][0]


def extract_palette_color_prompt(image_bytes: bytes, max_colors: int = 3) -> str:
    """업로드 이미지에서 대표 색상을 추출해 영문 팔레트 프롬프트 문자열로 반환합니다."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            rgba = ImageOps.exif_transpose(img).convert("RGBA")
            rgba.thumbnail((512, 512), Image.Resampling.LANCZOS)
        pal = extract_palette_lab(rgba, k=8, min_share=0.02)
        if not pal:
            return ""
        names: list[str] = []
        for lab_color in pal:
            cname = _lab_to_color_name(lab_color)
            if cname not in names:
                names.append(cname)
            if len(names) >= max_colors:
                break
        return f"{', '.join(names)} color palette" if names else ""
    except Exception as exc:
        logger.warning("Could not extract palette color prompt: %s", exc)
        return ""


def translate_pattern_prompt(user_text: str, mode: str = "tile", color_hint: str = "") -> str:
    """사용자 설명과 모드(반복 패턴 / 한 장 그림)를 SDXL-Turbo 영문 프롬프트로 조립합니다."""
    text = (user_text or "").strip()
    translated = text
    for ko, en in _KO_TO_EN_TERMS:
        if ko in translated:
            translated = translated.replace(ko, f" {en} ")
    # 남은 한글 음절은 제거해 SDXL-Turbo 토크나이저 노이즈를 줄이고, 비어 있으면 기본 모티프를 넣습니다.
    cleaned = " ".join(
        tok for tok in translated.split() if not all("\uac00" <= ch <= "\ud7a3" for ch in tok)
    ).strip()
    subject = cleaned or "delicate geometric stars and botanical motif"

    parts = [subject]
    if color_hint.strip():
        parts.append(color_hint.strip())

    if mode == "tile":
        parts.append(
            "seamless repeating tileable surface pattern, flat top-down 2D textile print, "
            "even soft lighting, high aesthetic luxury packaging paper, "
            "original pattern, no text, no logo, no people"
        )
    else:
        parts.append(
            "luxury boutique package front illustration artwork, centered balanced composition, "
            "clean editorial graphic print, soft studio colors, "
            "original pattern, no text, no logo, no people"
        )
    return ", ".join(parts)


def generate_package_pattern(
    prompt_text: str,
    mode: str = "tile",
    steps: int = 4,
    seed: int = 42,
    ref_image_bytes: Optional[bytes] = None,
    use_ref_palette: bool = False,
    zerogpu: bool = False,
) -> tuple[Image.Image, dict[str, Any]]:
    """릴스와 공유하는 SDXL-Turbo 파이프라인으로 512x512 패키지 패턴 또는 한 장 그림을 생성합니다.

    - 로컬 8GB 경로(``zerogpu=False``): 3D 엔진을 CPU로 내리고 ``enable_model_cpu_offload``를 사용합니다.
    - HF Space ZeroGPU 경로(``zerogpu=True``): ``enable_model_cpu_offload`` 없이 로드한 파이프라인을
      ``@spaces.GPU`` 함수 내부에서 ``.to("cuda")``로 올려 추론합니다.
    """
    from ..reels.background import SDXL_TURBO_LOCK, get_sdxl_turbo_pipe, offload_3d_engines

    t0 = time.perf_counter()
    if not zerogpu:
        offload_3d_engines()

    color_hint = (
        extract_palette_color_prompt(ref_image_bytes)
        if (use_ref_palette and ref_image_bytes)
        else ""
    )
    full_prompt = translate_pattern_prompt(prompt_text, mode=mode, color_hint=color_hint)
    safe_steps = max(1, min(4, int(steps)))

    with SDXL_TURBO_LOCK:
        pipe = get_sdxl_turbo_pipe(use_cpu_offload=not zerogpu)
        use_offload = (not zerogpu) and getattr(pipe, "_cpu_offload_enabled", False)
        if not use_offload and torch.cuda.is_available():
            pipe.to("cuda")

        if torch.cuda.is_available():
            torch.cuda.reset_peak_memory_stats()

        gen_device = "cpu" if (use_offload or not torch.cuda.is_available()) else "cuda"
        generator = torch.Generator(device=gen_device).manual_seed(int(seed))

        t_infer = time.perf_counter()
        with torch.no_grad():
            if mode == "tile":
                with circular_conv2d_padding([pipe.unet, pipe.vae]):
                    result_img = pipe(
                        prompt=full_prompt,
                        num_inference_steps=safe_steps,
                        guidance_scale=0.0,
                        width=512,
                        height=512,
                        generator=generator,
                    ).images[0].convert("RGB")
            else:
                result_img = pipe(
                    prompt=full_prompt,
                    num_inference_steps=safe_steps,
                    guidance_scale=0.0,
                    width=512,
                    height=512,
                    generator=generator,
                ).images[0].convert("RGB")

        infer_sec = time.perf_counter() - t_infer
        vram_gb = 0.0
        if torch.cuda.is_available():
            vram_gb = torch.cuda.max_memory_allocated() / (1024**3)
            if not use_offload and not zerogpu:
                pipe.to("cpu")
            gc.collect()
            torch.cuda.empty_cache()

    stats = {
        "total_sec": round(time.perf_counter() - t0, 2),
        "infer_sec": round(infer_sec, 2),
        "vram_gb": round(vram_gb, 2),
        "mode": mode,
        "steps": safe_steps,
        "prompt": full_prompt,
        "color_hint": color_hint,
        "size": f"{result_img.width}x{result_img.height}",
    }
    return result_img, stats
