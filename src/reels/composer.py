"""9:16 릴스 합성기: 배경 → 피사체(누끼 또는 GLB 회전) → 한글 배너 → H.264 MP4."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional, Tuple

import imageio.v2 as imageio
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .background import generate_reels_background
from .subject import prepare_product_rgba, render_glb_turntable_frames
from .typography import draw_text_centered, load_font

REELS_WIDTH, REELS_HEIGHT = 720, 1280
_GOLD = (197, 164, 103)


@dataclass(frozen=True)
class BannerCopy:
    """릴스 배너에 들어갈 문구 묶음(상단 태그 · 헤드라인 · 서브 카피 · CTA)입니다."""

    eyebrow: str
    headline: str
    subcopy: str
    cta: str


@dataclass(frozen=True)
class BannerFonts:
    """배너 문구 위치별로 미리 불러 둔 폰트 묶음입니다."""

    eyebrow: ImageFont.FreeTypeFont
    head: ImageFont.FreeTypeFont
    sub: ImageFont.FreeTypeFont
    cta: ImageFont.FreeTypeFont

    @classmethod
    def load(cls) -> "BannerFonts":
        """배너의 각 텍스트 위치에 사용할 폰트를 불러옵니다."""
        return cls(
            eyebrow=load_font(20, bold=True),
            head=load_font(44, bold=True),
            sub=load_font(23, bold=False),
            cta=load_font(24, bold=True),
        )


def _ease_out_cubic(x: float) -> float:
    """0과 1 사이의 값에 완만하게 감속하는 삼차 이징을 적용합니다."""
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def _build_vignette(W: int, H: int, is_dark: bool) -> Image.Image:
    """텍스트 가독성을 높이는 상단 부드러운 페이드와 하단 배너 스크림을 생성합니다."""
    vig_arr = np.zeros((H, W, 4), dtype=np.uint8)
    # 상단의 은은한 페이드
    top_h = int(H * 0.22)
    top_alpha = np.linspace(145 if is_dark else 165, 0, top_h, dtype=np.float32)[:, None]
    if is_dark:
        vig_arr[:top_h, :, 0:3] = 12
    else:
        vig_arr[:top_h, :, 0:3] = 250
    vig_arr[:top_h, :, 3] = top_alpha.astype(np.uint8)

    # 하단 에디토리얼 배너 스크림
    bot_h = int(H * 0.34)
    bot_alpha = np.linspace(0, 215 if is_dark else 225, bot_h, dtype=np.float32)[:, None]
    if is_dark:
        vig_arr[H - bot_h :, :, 0:3] = 14
    else:
        vig_arr[H - bot_h :, :, 0:3] = 248
    vig_arr[H - bot_h :, :, 3] = bot_alpha.astype(np.uint8)
    return Image.fromarray(vig_arr, mode="RGBA")


def _ken_burns_background(bg_base: Image.Image, W: int, H: int, t: float) -> Image.Image:
    """배경에 1.00에서 1.08배로 점진적으로 확대되는 줌을 적용합니다."""
    zoom = 1.0 + 0.08 * t
    zw, zh = int(W * zoom), int(H * zoom)
    bg_z = bg_base.resize((zw, zh), Image.Resampling.BILINEAR)
    ox = (zw - W) // 2
    oy = (zh - H) // 2
    return bg_z.crop((ox, oy, ox + W, oy + H)).convert("RGBA")


def _composite_subject(
    frame: Image.Image,
    subject: Image.Image,
    pw: int,
    ph: int,
    sec: float,
    W: int,
    H: int,
) -> Image.Image:
    """등장 확대와 부유 움직임을 적용하고 자연스럽게 숨 쉬는 바닥 그림자와 함께 피사체를 합성합니다."""
    enter = _ease_out_cubic(min(1.0, sec / 0.85))
    p_scale = 0.88 + 0.12 * enter
    float_y = int(round(math.sin(sec * 2.4) * 8.0))
    cur_pw = max(16, int(pw * p_scale))
    cur_ph = max(16, int(ph * p_scale))
    cur_prod = subject.resize((cur_pw, cur_ph), Image.Resampling.LANCZOS)

    # 등장 과정에서 제품 알파값을 부드럽게 페이드인합니다.
    if enter < 0.99:
        pa = cur_prod.split()[3].point(lambda v: int(v * enter))
        cur_prod.putalpha(pa)

    px = (W - cur_pw) // 2
    py = int(H * 0.44) - cur_ph // 2 + float_y + int((1.0 - enter) * 28)

    # 부유 높이에 맞춰 바닥 그림자가 숨 쉬듯 크기를 조절합니다.
    sh_w = int(cur_pw * (0.64 - 0.04 * math.sin(sec * 2.4)))
    sh_h = max(16, int(sh_w * 0.16))
    sh_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sh_draw = ImageDraw.Draw(sh_layer)
    sh_cx = W // 2
    sh_cy = int(H * 0.44) + cur_ph // 2 + 22
    sh_alpha = int(78 * enter)
    sh_draw.ellipse(
        (sh_cx - sh_w // 2, sh_cy - sh_h // 2, sh_cx + sh_w // 2, sh_cy + sh_h // 2),
        fill=(20, 18, 15, sh_alpha),
    )
    sh_layer = sh_layer.filter(ImageFilter.GaussianBlur(radius=14))
    frame = Image.alpha_composite(frame, sh_layer)

    frame.alpha_composite(cur_prod, (px, py))
    return frame


def _draw_banner(
    W: int,
    H: int,
    sec: float,
    is_dark: bool,
    copy: BannerCopy,
    fonts: BannerFonts,
) -> Image.Image:
    """텍스트 요소를 순차적으로 페이드인하는 에디토리얼 타이포그래피 오버레이를 생성합니다."""
    txt_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    tdraw = ImageDraw.Draw(txt_layer)

    fg_main = (250, 248, 245) if is_dark else (17, 17, 17)
    fg_sub = (210, 204, 194) if is_dark else (86, 80, 72)

    # 상단 보조 문구
    a_top = int(255 * _ease_out_cubic(min(1.0, sec / 0.6)))
    if copy.eyebrow.strip():
        draw_text_centered(tdraw, copy.eyebrow.strip(), W // 2, 74, fonts.eyebrow, (*fg_main, a_top))
        tdraw.line((W // 2 - 56, 112, W // 2 + 56, 112), fill=(*_GOLD, a_top), width=2)

    # 하단 제목(0.35초부터 시작)
    a_head = _ease_out_cubic(min(1.0, max(0.0, (sec - 0.35) / 0.65)))
    dy_head = int((1.0 - a_head) * 24)
    if copy.headline.strip() and a_head > 0.01:
        draw_text_centered(
            tdraw, copy.headline.strip(), W // 2, int(H * 0.74) + dy_head, fonts.head, (*fg_main, int(255 * a_head))
        )

    # 부가 문구(0.65초부터 시작)
    a_sub = _ease_out_cubic(min(1.0, max(0.0, (sec - 0.65) / 0.65)))
    dy_sub = int((1.0 - a_sub) * 18)
    if copy.subcopy.strip() and a_sub > 0.01:
        draw_text_centered(
            tdraw, copy.subcopy.strip(), W // 2, int(H * 0.805) + dy_sub, fonts.sub, (*fg_sub, int(240 * a_sub))
        )

    # 샴페인 골드 CTA 알약 모양 버튼(1.0초부터 시작)
    a_cta = _ease_out_cubic(min(1.0, max(0.0, (sec - 1.0) / 0.6)))
    if copy.cta.strip() and a_cta > 0.01:
        pill_w, pill_h = 340, 58
        px0 = (W - pill_w) // 2
        py0 = int(H * 0.875) + int((1.0 - a_cta) * 16)
        bg_pill = (197, 164, 103, int(245 * a_cta)) if is_dark else (17, 17, 17, int(245 * a_cta))
        txt_pill = (17, 17, 17, int(255 * a_cta)) if is_dark else (255, 255, 255, int(255 * a_cta))
        tdraw.rectangle((px0, py0, px0 + pill_w, py0 + pill_h), fill=bg_pill)
        draw_text_centered(tdraw, copy.cta.strip(), W // 2, py0 + 14, fonts.cta, txt_pill)

    return txt_layer


def generate_reels_mp4(
    product_image_path: str,
    out_mp4_path: str,
    preset_name: str = "파리 대리석 부티크 (Parisian Marble)",
    custom_bg_prompt: str = "",
    use_ai_bg: bool = True,
    brand_eyebrow: str = "MAISON CUBEPOP · EDITION N°01",
    headline: str = "나만의 3D 아트토이 컬렉션",
    subcopy: str = "사진 한 장으로 완성하는 프리미엄 3D 굿즈 & 패키징",
    cta_text: str = "지금 바로 만나보세요 →",
    duration_sec: float = 5.0,
    fps: int = 30,
    seed: int = 42,
    progress_cb: Optional[Callable[[str], None]] = None,
) -> Tuple[str, Image.Image, dict]:
    """9:16(720x1280) H.264 인스타그램 릴스 홍보 MP4와 표지 프레임 PIL 이미지를 생성합니다."""
    t0 = time.time()
    W, H = REELS_WIDTH, REELS_HEIGHT

    # 1. 배경
    bg_base = generate_reels_background(
        preset_name=preset_name,
        custom_prompt=custom_bg_prompt,
        use_ai_bg=use_ai_bg,
        width=W,
        height=H,
        seed=seed,
        progress_cb=progress_cb,
    )
    # 텍스트 대비를 위해 배경의 밝기에 따라 어두운지 밝은지 판별합니다.
    is_dark = float(np.mean(np.array(bg_base))) < 115.0

    # 2. 제품 누끼 또는 360° .GLB 3D 턴테이블 렌더링
    is_glb_input = Path(product_image_path).suffix.lower() in (".glb", ".gltf")
    glb_frames: Optional[list[Image.Image]] = None
    prod_rgba: Optional[Image.Image] = None

    if is_glb_input:
        if progress_cb:
            progress_cb("2/3 · 3D 모델(.GLB) 360° 턴테이블 렌더링 및 한글 배너를 준비하고 있습니다...")
        glb_frames = render_glb_turntable_frames(product_image_path, n_keyframes=36, size=460)
        pw, ph = glb_frames[0].size
    else:
        if progress_cb:
            progress_cb("2/3 · 3D 제품·피규어 누끼 합성 및 한글 배너 디자인을 준비하고 있습니다...")
        prod_rgba = prepare_product_rgba(product_image_path, max_w=int(W * 0.68), max_h=int(H * 0.44))
        pw, ph = prod_rgba.size

    vig = _build_vignette(W, H, is_dark)
    fonts = BannerFonts.load()
    copy = BannerCopy(eyebrow=brand_eyebrow, headline=headline, subcopy=subcopy, cta=cta_text)

    # 3. 프레임을 렌더링하여 H.264 MP4로 저장
    if progress_cb:
        progress_cb("3/3 · 9:16 인스타그램 릴스 홍보영상(MP4)을 렌더링하고 있습니다...")

    out_path = Path(out_mp4_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n_frames = max(30, int(round(duration_sec * fps)))
    cover_frame = None

    writer = imageio.get_writer(
        str(out_path),
        fps=fps,
        codec="libx264",
        quality=8,
        pixelformat="yuv420p",
        macro_block_size=8,
    )

    try:
        for i in range(n_frames):
            t = i / max(n_frames - 1, 1)  # 0.0 -> 1.0
            sec = i / float(fps)

            frame = _ken_burns_background(bg_base, W, H, t)
            frame = Image.alpha_composite(frame, vig)

            if is_glb_input and glb_frames:
                subject = glb_frames[int((t * len(glb_frames)) % len(glb_frames))]
            else:
                subject = prod_rgba
            frame = _composite_subject(frame, subject, pw, ph, sec, W, H)

            txt_layer = _draw_banner(W, H, sec, is_dark, copy, fonts)
            frame = Image.alpha_composite(frame, txt_layer).convert("RGB")
            if i == int(n_frames * 0.6):
                cover_frame = frame.copy()

            writer.append_data(np.asarray(frame))
    finally:
        writer.close()

    elapsed = round(time.time() - t0, 1)
    stats = {"elapsed_sec": elapsed, "frames": n_frames, "resolution": f"{W}x{H}", "ai_bg": use_ai_bg}
    return str(out_path), cover_frame or bg_base, stats
