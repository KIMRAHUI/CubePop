"""Stability AI SF3D를 활용해 로컬 GPU에서 이미지를 PBR 텍스처가 포함된 3D 모델로 변환합니다."""

from __future__ import annotations

import io
import logging
import sys
import time
from typing import Any

import numpy as np
from PIL import Image, ImageOps

from .config import SF3D_DIR

logger = logging.getLogger("cubepop.sf3d")

if str(SF3D_DIR) not in sys.path:
    sys.path.insert(0, str(SF3D_DIR))

_SF3D_CACHE: dict[str, Any] = {}


def offload_sf3d_to_cpu() -> None:
    """SDXL-Turbo 실행 전에 SF3D 모델을 CPU 메모리로 옮겨 GPU 메모리 충돌을 방지합니다."""
    import gc
    import torch

    model = _SF3D_CACHE.get("model")
    if model is not None:
        model.to("cpu")
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def load_rembg_session():
    """SF3D와 SPAR3D 엔진이 함께 사용하는 배경 제거 세션을 불러옵니다."""
    if "rembg_session" not in _SF3D_CACHE:
        import rembg

        _SF3D_CACHE["rembg_session"] = rembg.new_session()
    return _SF3D_CACHE["rembg_session"]


def load_sf3d_pipeline():
    """SF3D 추론 모델과 배경 제거 세션을 불러오고, 이미 로드된 자원은 재사용합니다."""
    import torch

    # 사용자가 엔진을 전환한 경우 SPAR3D가 사용 중인 GPU 메모리를 해제합니다.
    try:
        from .spar3d_engine import offload_spar3d_to_cpu

        offload_spar3d_to_cpu()
    except Exception as exc:
        logger.warning("Could not offload SPAR3D before SF3D: %s", exc)

    if "model" in _SF3D_CACHE:
        model = _SF3D_CACHE["model"]
        device = _SF3D_CACHE["device"]
        model.to(device)
        return model, load_rembg_session(), device

    from sf3d.system import SF3D

    device = "cuda:0" if torch.cuda.is_available() else "cpu"
    model = SF3D.from_pretrained(
        "stabilityai/stable-fast-3d",
        config_name="config.yaml",
        weight_name="model.safetensors",
    )
    model.to(device)
    model.eval()

    rembg_session = load_rembg_session()
    _SF3D_CACHE["model"] = model
    _SF3D_CACHE["device"] = device
    return model, rembg_session, device


def _smart_cutout_rgba(img_rgb: Image.Image, rembg_session) -> Image.Image:
    """배경을 제거하고 가장자리 잔상과 작은 내부 구멍을 정리한 RGBA 이미지를 만듭니다."""
    from scipy.ndimage import binary_fill_holes, label
    from sf3d.utils import remove_background

    rgba = remove_background(img_rgb.convert("RGB"), rembg_session).convert("RGBA")
    r_arr = np.array(rgba)
    alpha = r_arr[:, :, 3]
    # 희미한 가장자리 알파를 제거해 SF3D가 실루엣에 어두운 테두리를 굽지 않도록 합니다.
    clean_alpha = np.where(alpha < 96, 0, alpha).astype(np.uint8)
    fg = clean_alpha > 128
    filled = binary_fill_holes(fg)
    holes = filled & (~fg)
    if np.any(holes):
        labeled, n_holes = label(holes)
        max_small_hole = max(64, int(fg.sum() * 0.015))
        for hid in range(1, n_holes + 1):
            h_mask = labeled == hid
            if int(h_mask.sum()) <= max_small_hole:
                clean_alpha[h_mask] = 255
    r_arr[:, :, 3] = clean_alpha
    return Image.fromarray(r_arr, mode="RGBA")


def _preprocess_rgba(image_bytes: bytes, rembg_session, foreground_ratio: float = 0.85) -> Image.Image:
    """흰색 부분은 보존하면서 배경을 제거하고, SF3D 입력용 RGBA 이미지의 크기와 색을 보정합니다."""
    from sf3d.utils import resize_foreground

    img = Image.open(io.BytesIO(image_bytes))
    img = ImageOps.exif_transpose(img)
    if max(img.size) > 1024:
        img.thumbnail((1024, 1024), Image.Resampling.LANCZOS)

    if img.mode == "RGBA":
        alpha = np.array(img)[:, :, 3]
        has_alpha = float((alpha < 25).mean()) >= 0.02 and float((alpha > 25).mean()) >= 0.02
        rgba = img if has_alpha else _smart_cutout_rgba(img.convert("RGB"), rembg_session)
    else:
        rgba = _smart_cutout_rgba(img.convert("RGB"), rembg_session)

    rgba = resize_foreground(rgba, foreground_ratio).convert("RGBA")

    # 어두운 가장자리에 남은 초록 반사광을 완화해 잔디색이 텍스처에 반영되지 않도록 합니다.
    arr = np.array(rgba, dtype=np.float32)
    rgb = arr[:, :, :3] / 255.0
    alpha_mask = arr[:, :, 3] > 25
    luma = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    green_excess = np.clip(rgb[:, :, 1] - np.maximum(rgb[:, :, 0], rgb[:, :, 2]), 0.0, 1.0)
    spill = np.clip(green_excess * 4.5, 0.0, 1.0) * np.clip(1.0 - luma, 0.0, 1.0)
    neutral = luma[:, :, None]
    rgb_clean = rgb * (1.0 - spill[:, :, None] * 0.85) + neutral * (spill[:, :, None] * 0.85)
    arr[:, :, :3] = np.where(alpha_mask[:, :, None], np.clip(rgb_clean * 255.0, 0, 255), arr[:, :, :3])
    return Image.fromarray(arr.astype(np.uint8), mode="RGBA")


def generate_3d_sf3d(
    image_bytes: bytes,
    texture_resolution: int = 1024,
    remesh_option: str = "triangle",
    foreground_ratio: float = 0.85,
) -> tuple[bytes, dict[str, Any]]:
    """입력 이미지로 SF3D 추론을 수행하고 크기를 정규화한 GLB 모델과 실행 정보를 반환합니다."""
    import torch

    t0 = time.perf_counter()
    model, rembg_session, device = load_sf3d_pipeline()
    t_load = time.perf_counter()

    input_rgba = _preprocess_rgba(image_bytes, rembg_session, foreground_ratio=foreground_ratio)

    with torch.no_grad():
        try:
            mesh, _ = model.run_image(
                input_rgba,
                bake_resolution=int(texture_resolution),
                remesh=remesh_option,
                vertex_count=25000 if remesh_option == "triangle" else -1,
            )
        except Exception as exc:
            logger.warning("SF3D remesh=%s failed (%s); falling back to remesh='none'", remesh_option, exc)
            mesh, _ = model.run_image(
                input_rgba,
                bake_resolution=int(texture_resolution),
                remesh="none",
                vertex_count=-1,
            )

    # 갤러리에서 일관된 크기로 보이도록 모델을 중앙에 배치하고 크기를 정규화합니다.
    bounds = mesh.bounds
    center = (bounds[0] + bounds[1]) / 2.0
    mesh.apply_translation(-center)
    scale = float(np.max(mesh.extents))
    if scale > 1e-6:
        mesh.apply_scale(1.8 / scale)

    buf = io.BytesIO()
    mesh.export(buf, file_type="glb")
    glb_bytes = buf.getvalue()

    vram_gb = 0.0
    if torch.cuda.is_available():
        vram_gb = torch.cuda.max_memory_allocated() / (1024 ** 3)
        torch.cuda.empty_cache()

    elapsed = time.perf_counter() - t0
    infer_only = time.perf_counter() - t_load
    telemetry = {
        "total_sec": round(elapsed, 2),
        "infer_sec": round(infer_only, 2),
        "vram_gb": round(vram_gb, 2),
        "vertices": int(len(mesh.vertices)),
        "faces": int(len(mesh.faces)),
        "texture_res": int(texture_resolution),
        "device": device,
    }
    return glb_bytes, telemetry
