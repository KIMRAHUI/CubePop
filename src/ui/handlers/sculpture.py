"""탭 01에서 SF3D 모델 생성과 표면·조명 재보정을 처리합니다."""

from __future__ import annotations

import io
import json
import logging
from pathlib import Path
from typing import Any, Optional

import gradio as gr
import numpy as np
from PIL import Image, ImageOps

from ... import config
from ...config import LIBRARY_DIR
from ...mesh_polish import extract_palette_lab, polish_glb_surface
from ...sf3d_engine import _smart_cutout_rgba, generate_3d_sf3d, load_rembg_session
from ...viewers import (
    build_empty_sculpture_stage_html,
    build_glb_viewer_html,
    build_pointcloud_editor_html,
)
from ..components import status_error, status_ok
from ..examples import list_example_assets
from ..guards import clamp_float, validate_image_file
from ..library import save_glb_export
from ..presets import (
    DEFAULT_AO_SHADING,
    DEFAULT_CHROMA_SCALE,
    DEFAULT_TONE_MAPPING,
    ENGINE_MAP,
    QUALITY_MAP,
    SCULPTURE_FINISH_MAP,
    STUDIO_BACKDROPS,
    TONE_MAPPING_MAP,
)

logger = logging.getLogger("cubepop.ui.sculpture")

try:
    import spaces  # type: ignore[import-not-found]

    _zerogpu_decorator = spaces.GPU(duration=60)
except ImportError:

    def _zerogpu_decorator(fn):
        return fn


STAGE_HEIGHT = 636
EMPTY_STAGE_HEIGHT = 700


def render_sculpture_stage(
    raw_glb: Optional[bytes],
    glb_name: str,
    palette_lab: Optional[list],
    shadow_lift: float,
    surface_finish: str,
    exposure: float,
    auto_rotate: bool,
    bg_preset: str,
    add_display_base: bool = True,
    harmonize_backside: bool = True,
    color_snap: bool = True,
    tone_mapping_label: str = DEFAULT_TONE_MAPPING,
    chroma_scale: float = DEFAULT_CHROMA_SCALE,
    ao_shading: bool = DEFAULT_AO_SHADING,
) -> tuple[str, Any]:
    """캐시된 원본 GLB의 표면을 GPU 연산 없이 다시 보정하고 뷰어와 다운로드 항목을 갱신합니다."""
    if not raw_glb:
        return build_empty_sculpture_stage_html(EMPTY_STAGE_HEIGHT), gr.update(visible=False)

    bg_hex = STUDIO_BACKDROPS.get(bg_preset, "#F6F3ED")
    tone_mapping = TONE_MAPPING_MAP.get(tone_mapping_label, "neutral")
    roughness, metallic, remove_noisy_normal = SCULPTURE_FINISH_MAP.get(
        surface_finish, (0.44, 0.02, True)
    )

    display_glb = raw_glb
    try:
        display_glb = polish_glb_surface(
            glb_bytes=raw_glb,
            shadow_lift=float(shadow_lift),
            roughness=roughness,
            metallic=metallic,
            remove_noisy_normal=remove_noisy_normal,
            add_display_base=bool(add_display_base),
            harmonize_backside=bool(harmonize_backside),
            palette_lab=palette_lab if color_snap else None,
            chroma_scale=float(chroma_scale),
            ao_shading=bool(ao_shading),
        )
    except Exception:
        logger.exception("Surface polish failed; showing raw SF3D mesh")
        display_glb = raw_glb

    viewer_html = build_glb_viewer_html(
        display_glb,
        bg_color=bg_hex,
        auto_rotate=auto_rotate,
        exposure=float(exposure),
        tone_mapping=tone_mapping,
        height=STAGE_HEIGHT,
    )
    export_path = save_glb_export(display_glb, glb_name or "cubepop_sculpture")
    return viewer_html, gr.update(value=export_path, label="3D 모델 (.GLB) 다운로드", visible=True)


def _input_palette(img_bytes: bytes) -> Optional[list]:
    """입력 사진에서 배경을 제거한 뒤 피사체의 색상 팔레트를 추출합니다."""
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(img_bytes)))
        img.thumbnail((768, 768), Image.Resampling.LANCZOS)
        if img.mode != "RGBA":
            img = _smart_cutout_rgba(img.convert("RGB"), load_rembg_session())
        return extract_palette_lab(img)
    except Exception as exc:
        logger.warning("Could not extract input colour palette: %s", exc)
        return None


def _save_to_library(img_bytes: bytes, stem: str) -> None:
    """원본 이미지를 저장해 3번 탭에서 바로 선택할 수 있게 합니다."""
    try:
        Image.open(io.BytesIO(img_bytes)).convert("RGBA").save(LIBRARY_DIR / f"{stem}_figurine.png")
    except Exception as exc:
        logger.warning("Could not save source artwork to library: %s", exc)


@_zerogpu_decorator
def on_generate_3d(
    image_path: Optional[str],
    engine_label: str,
    quality_label: str,
    shadow_lift: float,
    surface_finish: str,
    exposure: float,
    auto_rotate: bool,
    bg_preset: str,
    add_display_base: bool,
    harmonize_backside: bool,
    color_snap: bool,
    tone_mapping_label: str = DEFAULT_TONE_MAPPING,
    chroma_scale: float = DEFAULT_CHROMA_SCALE,
    ao_shading: bool = DEFAULT_AO_SHADING,
    progress=gr.Progress(track_tqdm=False),
):
    """업로드한 이미지로 3D 모델을 생성하고 갤러리·다운로드 정보를 반환합니다."""
    if config.DEMO_MODE and not config.DEMO_ALLOW_CPU_GEN:
        return (
            gr.update(),
            gr.update(),
            gr.update(),
            None,
            None,
            gr.update(),
            gr.update(),
            gr.update(visible=False),
            status_error("웹 데모 버전에서는 예시 갤러리를 통해 3D 모델과 질감·조명을 체험할 수 있습니다."),
        )

    img_bytes, img_err = validate_image_file(image_path)
    if img_err or not img_bytes:
        return (
            None,
            "cubepop_sculpture",
            None,
            None,
            None,
            build_empty_sculpture_stage_html(EMPTY_STAGE_HEIGHT),
            gr.update(visible=False),
            gr.update(visible=False),
            status_error(img_err or "먼저 제품 · 피규어 사진을 업로드해 주세요."),
        )

    stem = Path(image_path).stem
    tex_res = QUALITY_MAP.get(quality_label, 1024)

    try:
        engine = ENGINE_MAP.get(engine_label, "sf3d")
        pointcloud: Optional[np.ndarray] = None
        if engine == "spar3d":
            from ...spar3d_engine import generate_3d_spar3d

            progress(0.25, desc="")
            raw_glb, tel, pointcloud = generate_3d_spar3d(
                image_bytes=img_bytes,
                texture_resolution=tex_res,
                remesh_option="none",
                foreground_ratio=1.3,
            )
        else:
            progress(0.25, desc="")
            raw_glb, tel = generate_3d_sf3d(
                image_bytes=img_bytes,
                texture_resolution=tex_res,
                remesh_option="none",
                foreground_ratio=0.85,
            )
        total_sec = round(tel["infer_sec"], 1)

        progress(0.88, desc="")
        palette = _input_palette(img_bytes)

        viewer_html, dl_update = render_sculpture_stage(
            raw_glb=raw_glb,
            glb_name=f"{stem}_3d",
            palette_lab=palette,
            shadow_lift=shadow_lift,
            surface_finish=surface_finish,
            exposure=exposure,
            auto_rotate=auto_rotate,
            bg_preset=bg_preset,
            add_display_base=add_display_base,
            harmonize_backside=harmonize_backside,
            color_snap=color_snap,
            tone_mapping_label=tone_mapping_label,
            chroma_scale=chroma_scale,
            ao_shading=ao_shading,
        )
        return (
            raw_glb,
            f"{stem}_3d",
            palette,
            pointcloud,
            img_bytes,
            viewer_html,
            dl_update,
            gr.update(visible=(pointcloud is not None)),
            "",
        )

    except Exception as exc:
        logger.exception("3D generation failed")
        return (
            None,
            f"{stem}_3d",
            None,
            None,
            None,
            build_empty_sculpture_stage_html(EMPTY_STAGE_HEIGHT),
            gr.update(visible=False),
            gr.update(visible=False),
            status_error(str(exc), title="생성 중 오류 발생"),
        )


def on_open_pointcloud_editor(
    pointcloud: Optional[np.ndarray],
    bg_preset: str,
) -> tuple[str, str]:
    """갤러리 영역을 Three.js 점 구름 편집기로 전환합니다."""
    if pointcloud is None or len(pointcloud) == 0:
        return gr.update(), status_error("편집할 점 구름 데이터가 없습니다. 먼저 SPAR3D로 생성해 주세요.")
    bg_hex = STUDIO_BACKDROPS.get(bg_preset, "#F6F3ED")
    editor_html = build_pointcloud_editor_html(pointcloud, bg_color=bg_hex, height=STAGE_HEIGHT)
    msg = status_ok(
        "점 구름 편집 모드",
        "<code>Shift + 드래그</code> 또는 <strong>브러시 모드</strong>로 불필요한 점을 선택한 뒤 "
        "<strong>선택 지우기 → 이 점 구름으로 다시 만들기</strong>를 누르세요.",
    )
    return editor_html, msg


def on_regenerate_from_pointcloud(
    keep_payload: str,
    src_bytes: Optional[bytes],
    pointcloud: Optional[np.ndarray],
    glb_name: str,
    palette_lab: Optional[list],
    quality_label: str,
    shadow_lift: float,
    surface_finish: str,
    exposure: float,
    auto_rotate: bool,
    bg_preset: str,
    add_display_base: bool,
    harmonize_backside: bool,
    color_snap: bool,
    tone_mapping_label: str = DEFAULT_TONE_MAPPING,
    chroma_scale: float = DEFAULT_CHROMA_SCALE,
    ao_shading: bool = DEFAULT_AO_SHADING,
    progress=gr.Progress(track_tqdm=False),
):
    """편집 후 남긴 점 구름을 바탕으로 SPAR3D 메쉬를 다시 생성합니다."""
    if not src_bytes or pointcloud is None or len(pointcloud) == 0:
        return (
            gr.update(),
            gr.update(),
            gr.update(),
            gr.update(),
            status_error("원본 이미지 또는 점 구름 정보가 없어 재생성할 수 없습니다."),
        )

    try:
        parsed = json.loads(keep_payload or "{}")
        keep = parsed.get("keep") if isinstance(parsed, dict) else parsed
        colors_in = parsed.get("colors") if isinstance(parsed, dict) else None
        if not isinstance(keep, list) or len(keep) == 0:
            raise ValueError("남겨진 점이 없습니다. 최소 16개 이상의 점을 남겨주세요.")

        n = len(pointcloud)
        valid_pairs = [
            (int(idx), pos)
            for pos, idx in enumerate(keep)
            if isinstance(idx, (int, float)) and 0 <= int(idx) < n
        ]
        if len(valid_pairs) < 16:
            raise ValueError("최소 16개 이상의 점이 남아야 3D 모델을 다시 만들 수 있습니다.")

        valid_idx = [p[0] for p in valid_pairs]
        edited_pc = np.ascontiguousarray(pointcloud[valid_idx].copy(), dtype=np.float32)
        if isinstance(colors_in, list) and len(colors_in) == len(keep):
            rgb_rows = [colors_in[p[1]] for p in valid_pairs]
            rgb_arr = np.asarray(rgb_rows, dtype=np.float32)
            if rgb_arr.shape == (len(valid_idx), 3):
                edited_pc[:, 3:6] = np.clip(rgb_arr, 0.0, 1.0)
        tex_res = QUALITY_MAP.get(quality_label, 1024)

        from ...spar3d_engine import regenerate_from_pointcloud

        progress(0.25, desc="")
        raw_glb, tel, new_pc = regenerate_from_pointcloud(
            image_bytes=src_bytes,
            pointcloud=edited_pc,
            texture_resolution=tex_res,
            remesh_option="none",
            foreground_ratio=1.3,
        )
        total_sec = round(tel["infer_sec"], 1)

        progress(0.88, desc="")
        viewer_html, dl_update = render_sculpture_stage(
            raw_glb=raw_glb,
            glb_name=glb_name or "cubepop_sculpture",
            palette_lab=palette_lab,
            shadow_lift=shadow_lift,
            surface_finish=surface_finish,
            exposure=exposure,
            auto_rotate=auto_rotate,
            bg_preset=bg_preset,
            add_display_base=add_display_base,
            harmonize_backside=harmonize_backside,
            color_snap=color_snap,
            tone_mapping_label=tone_mapping_label,
            chroma_scale=chroma_scale,
            ao_shading=ao_shading,
        )
        return raw_glb, (new_pc if new_pc is not None else edited_pc), viewer_html, dl_update, ""

    except Exception as exc:
        logger.exception("Point cloud regeneration failed")
        return (
            gr.update(),
            gr.update(),
            gr.update(),
            gr.update(),
            status_error(str(exc), title="점 구름 재생성 오류"),
        )


def load_example_sculpture(
    index: int,
    shadow_lift: float,
    surface_finish: str,
    exposure: float,
    auto_rotate: bool,
    bg_preset: str,
    add_display_base: bool,
    harmonize_backside: bool,
    color_snap: bool,
    tone_mapping_label: str = DEFAULT_TONE_MAPPING,
    chroma_scale: float = DEFAULT_CHROMA_SCALE,
    ao_shading: bool = DEFAULT_AO_SHADING,
):
    """예시 갤러리에서 선택한 GLB를 원본으로 불러와 3D 스테이지를 갱신합니다."""
    assets = list_example_assets()
    if not assets or index < 0 or index >= len(assets):
        return (
            None,
            "cubepop_sculpture",
            None,
            build_empty_sculpture_stage_html(EMPTY_STAGE_HEIGHT),
            gr.update(visible=False),
            "",
        )

    chosen = assets[index]
    try:
        raw_glb = chosen.glb_path.read_bytes()
        viewer_html, dl_update = render_sculpture_stage(
            raw_glb=raw_glb,
            glb_name=chosen.glb_path.stem,
            palette_lab=None,
            shadow_lift=shadow_lift,
            surface_finish=surface_finish,
            exposure=exposure,
            auto_rotate=auto_rotate,
            bg_preset=bg_preset,
            add_display_base=add_display_base,
            harmonize_backside=harmonize_backside,
            color_snap=color_snap,
            tone_mapping_label=tone_mapping_label,
            chroma_scale=chroma_scale,
            ao_shading=ao_shading,
        )
        return raw_glb, chosen.glb_path.stem, None, viewer_html, dl_update, ""
    except Exception as exc:
        logger.exception("Failed to load example GLB: %s", chosen.glb_path)
        return (
            None,
            "cubepop_sculpture",
            None,
            build_empty_sculpture_stage_html(EMPTY_STAGE_HEIGHT),
            gr.update(visible=False),
            status_error(str(exc), title="예시 모델 불러오기 오류"),
        )


def on_select_example(
    evt: gr.SelectData,
    shadow_lift: float,
    surface_finish: str,
    exposure: float,
    auto_rotate: bool,
    bg_preset: str,
    add_display_base: bool,
    harmonize_backside: bool,
    color_snap: bool,
    tone_mapping_label: str = DEFAULT_TONE_MAPPING,
    chroma_scale: float = DEFAULT_CHROMA_SCALE,
    ao_shading: bool = DEFAULT_AO_SHADING,
):
    """Gradio Gallery 클릭 이벤트를 예시 3D 모델 로더로 전달합니다."""
    idx = int(evt.index) if evt is not None and evt.index is not None else -1
    return load_example_sculpture(
        idx,
        shadow_lift,
        surface_finish,
        exposure,
        auto_rotate,
        bg_preset,
        add_display_base,
        harmonize_backside,
        color_snap,
        tone_mapping_label,
        chroma_scale,
        ao_shading,
    )
