"""Stability AI SPAR3D를 사용해 로컬 GPU에서 이미지를 3D 모델로 변환합니다.

SPAR3D는 보이지 않는 뒷면까지 포함한 컬러 점 구름을 먼저 추출한 뒤 이를 바탕으로
메쉬를 생성하므로, SF3D보다 뒷면 형상이 덜 추정에 의존합니다. 8GB GPU에서는
단계별로 세 하위 네트워크를 CPU와 GPU 사이에서 이동하는 저용량 모드로 실행합니다.
"""

from __future__ import annotations

import io
import logging
import os
import sys
import time
from typing import Any, Optional

import numpy as np
from PIL import Image, ImageOps

from .config import SPAR3D_DIR

logger = logging.getLogger("cubepop.spar3d")

if str(SPAR3D_DIR) not in sys.path:
    sys.path.insert(0, str(SPAR3D_DIR))

SPAR3D_REPO_ID = "stabilityai/stable-point-aware-3d"
# 8GB 그래픽 카드에는 저용량 모드가 필요합니다. 12GB 이상에서는 CUBEPOP_SPAR3D_FULL_VRAM=1로 전체 VRAM 모드를 사용할 수 있습니다.
LOW_VRAM = os.environ.get("CUBEPOP_SPAR3D_FULL_VRAM", "0") != "1"

_SPAR3D_CACHE: dict[str, Any] = {}


def offload_spar3d_to_cpu() -> None:
    """SF3D나 SDXL-Turbo가 사용할 수 있도록 SPAR3D의 GPU 메모리를 해제합니다."""
    import gc

    import torch

    model = _SPAR3D_CACHE.get("model")
    if model is not None:
        if getattr(model, "is_low_vram", False):
            # 저용량 모드는 CPU에 state_dict를 유지하고 필요할 때 모듈을 다시 구성합니다.
            model._unload_pdiff_modules()
            model._unload_main_modules()
            model._unload_estimator_modules()
        else:
            model.to("cpu")
    gc.collect()
    if torch.cuda.is_available():
        torch.cuda.empty_cache()


def load_spar3d_pipeline():
    """다른 엔진의 GPU 메모리를 해제한 뒤 SPAR3D 모델을 불러오거나 기존 모델을 재사용합니다."""
    import torch

    from .sf3d_engine import offload_sf3d_to_cpu

    offload_sf3d_to_cpu()
    try:
        from .reels.background import offload_sdxl_to_cpu

        offload_sdxl_to_cpu()
    except Exception as exc:  # 이 단계에서 릴스 의존성은 선택 사항입니다.
        logger.warning("Could not offload SDXL-Turbo before SPAR3D: %s", exc)

    if "model" in _SPAR3D_CACHE:
        model = _SPAR3D_CACHE["model"]
        if not getattr(model, "is_low_vram", False):
            model.to(_SPAR3D_CACHE["device"])
        return model, _SPAR3D_CACHE["device"]

    from spar3d.system import SPAR3D

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = SPAR3D.from_pretrained(
        SPAR3D_REPO_ID,
        config_name="config.yaml",
        weight_name="model.safetensors",
        low_vram_mode=LOW_VRAM,
    )
    model.to(device)
    model.eval()

    _SPAR3D_CACHE["model"] = model
    _SPAR3D_CACHE["device"] = device
    return model, device


def _prepare_rgba(image_bytes: bytes, foreground_ratio: float) -> Image.Image:
    """SF3D와 같은 방식으로 배경을 제거하고 SPAR3D 입력에 맞춰 정사각형 전경을 자릅니다."""
    from spar3d.utils import foreground_crop

    from .sf3d_engine import _smart_cutout_rgba, load_rembg_session

    img = ImageOps.exif_transpose(Image.open(io.BytesIO(image_bytes)))
    if max(img.size) > 1024:
        img.thumbnail((1024, 1024), Image.Resampling.LANCZOS)

    if img.mode == "RGBA":
        alpha = np.array(img)[:, :, 3]
        has_alpha = float((alpha < 25).mean()) >= 0.02 and float((alpha > 25).mean()) >= 0.02
        rgba = img if has_alpha else _smart_cutout_rgba(img.convert("RGB"), load_rembg_session())
    else:
        rgba = _smart_cutout_rgba(img.convert("RGB"), load_rembg_session())

    return foreground_crop(rgba.convert("RGBA"), crop_ratio=foreground_ratio)


def _extract_pointcloud_np(global_dict: dict[str, Any]) -> Optional[np.ndarray]:
    """SPAR3D 결과에서 기본 좌표계 기준 (N, 6) float32 점 구름 배열을 추출합니다."""
    pc_tensor = global_dict.get("pointcloud")
    if pc_tensor is not None:
        arr = pc_tensor.detach().cpu().numpy()
        if arr.ndim == 3:
            arr = arr[0]
        if arr.ndim == 2 and arr.shape[1] >= 6:
            return np.ascontiguousarray(arr[:, :6], dtype=np.float32)

    pcs = global_dict.get("point_clouds")
    if pcs:
        pc = pcs[0]
        xyz = np.asarray(pc.vertices, dtype=np.float32)
        rgb = np.asarray(pc.colors, dtype=np.float32)[:, :3] / 255.0
        if len(xyz) > 0 and len(xyz) == len(rgb):
            return np.ascontiguousarray(np.concatenate([xyz, rgb], axis=-1), dtype=np.float32)
    return None


def _run_spar3d_core(
    image_bytes: bytes,
    texture_resolution: int = 1024,
    remesh_option: str = "none",
    foreground_ratio: float = 1.3,
    pointcloud: Optional[np.ndarray] = None,
) -> tuple[bytes, dict[str, Any], Optional[np.ndarray]]:
    """새 모델 생성과 점 구름 기반 재생성에서 함께 사용하는 SPAR3D 추론을 수행합니다."""
    import torch

    t0 = time.perf_counter()
    model, device = load_spar3d_pipeline()
    t_load = time.perf_counter()

    input_rgba = _prepare_rgba(image_bytes, foreground_ratio)
    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()

    with torch.no_grad():
        mesh, global_dict = model.run_image(
            input_rgba,
            bake_resolution=int(texture_resolution),
            remesh=remesh_option,
            vertex_count=-1,
            pointcloud=pointcloud,
            return_points=True,
        )

    pc_np = _extract_pointcloud_np(global_dict)

    # SF3D와 같은 방식으로 갤러리 표시를 위해 모델을 중앙에 배치하고 크기를 정규화합니다.
    bounds = mesh.bounds
    mesh.apply_translation(-(bounds[0] + bounds[1]) / 2.0)
    scale = float(np.max(mesh.extents))
    if scale > 1e-6:
        mesh.apply_scale(1.8 / scale)

    buf = io.BytesIO()
    mesh.export(buf, file_type="glb")

    vram_gb = 0.0
    if torch.cuda.is_available():
        vram_gb = torch.cuda.max_memory_allocated() / (1024**3)
        torch.cuda.empty_cache()

    telemetry = {
        "total_sec": round(time.perf_counter() - t0, 2),
        "infer_sec": round(time.perf_counter() - t_load, 2),
        "vram_gb": round(vram_gb, 2),
        "vertices": int(len(mesh.vertices)),
        "faces": int(len(mesh.faces)),
        "points": int(len(pc_np)) if pc_np is not None else 0,
        "texture_res": int(texture_resolution),
        "device": device,
        "low_vram": LOW_VRAM,
    }
    return buf.getvalue(), telemetry, pc_np


def generate_3d_spar3d(
    image_bytes: bytes,
    texture_resolution: int = 1024,
    remesh_option: str = "none",
    foreground_ratio: float = 1.3,
) -> tuple[bytes, dict[str, Any], Optional[np.ndarray]]:
    """로컬 SPAR3D 추론을 실행하고 GLB 데이터, 실행 정보와 점 구름을 반환합니다."""
    return _run_spar3d_core(
        image_bytes=image_bytes,
        texture_resolution=texture_resolution,
        remesh_option=remesh_option,
        foreground_ratio=foreground_ratio,
        pointcloud=None,
    )


def regenerate_from_pointcloud(
    image_bytes: bytes,
    pointcloud: np.ndarray,
    texture_resolution: int = 1024,
    remesh_option: str = "none",
    foreground_ratio: float = 1.3,
) -> tuple[bytes, dict[str, Any], Optional[np.ndarray]]:
    """편집한 점 구름을 조건으로 사용해 같은 입력 이미지에서 3D 메쉬를 다시 생성합니다."""
    pc_arr = np.asarray(pointcloud, dtype=np.float32)
    if pc_arr.ndim != 2 or pc_arr.shape[1] != 6 or pc_arr.shape[0] == 0:
        raise ValueError("편집된 점 구름이 비어 있거나 형식이 올바르지 않습니다.")
    return _run_spar3d_core(
        image_bytes=image_bytes,
        texture_resolution=texture_resolution,
        remesh_option=remesh_option,
        foreground_ratio=foreground_ratio,
        pointcloud=np.ascontiguousarray(pc_arr, dtype=np.float32),
    )
