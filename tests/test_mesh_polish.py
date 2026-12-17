"""3D 메시 후처리(팔레트 블렌딩 · 입체 그늘 · 받침대 합성) 단위 테스트입니다."""

from __future__ import annotations

import io

import numpy as np
import trimesh
from PIL import Image

from src.mesh_polish import (
    _compute_vertex_ao,
    _snap_texture_to_palette,
    extract_palette_lab,
    polish_glb_surface,
)


def _make_textured_glb() -> bytes:
    """CPU에서 빠르게 테스트할 수 있도록 UV 텍스처가 입혀진 작은 GLB 구체를 메모리에서 만듭니다."""
    mesh = trimesh.creation.icosphere(subdivisions=2, radius=0.8)
    verts = np.asarray(mesh.vertices)
    u = 0.5 + np.arctan2(verts[:, 2], verts[:, 0]) / (2 * np.pi)
    v = 0.5 - np.arcsin(np.clip(verts[:, 1] / 0.8, -1.0, 1.0)) / np.pi
    uv = np.stack([u, v], axis=-1).astype(np.float32)

    tex = Image.new("RGB", (128, 128), color=(235, 215, 185))
    mat = trimesh.visual.material.PBRMaterial(
        baseColorTexture=tex,
        roughnessFactor=0.5,
        metallicFactor=0.0,
    )
    mesh.visual = trimesh.visual.texture.TextureVisuals(uv=uv, material=mat)
    buf = io.BytesIO()
    mesh.export(buf, file_type="glb")
    return buf.getvalue()


def test_extract_palette_lab_and_soft_snap():
    """두 가지 색 이미지에서 팔레트를 2색 이상 뽑고, 텍스처 색 보정 결과의 크기와 모드가 유지되는지 확인합니다."""
    # 크림 + 다크 브라운 두 가지 색으로 칠한 아트토이 참고 이미지
    img = Image.new("RGBA", (128, 128), color=(240, 224, 198, 255))
    for y in range(20, 44):
        for x in range(20, 44):
            img.putpixel((x, y), (45, 32, 24, 255))

    pal = extract_palette_lab(img)
    assert pal is not None and len(pal) >= 2

    tex = Image.new("RGB", (64, 64), color=(230, 210, 180))
    snapped = _snap_texture_to_palette(tex, pal, chroma_scale=0.88)
    assert snapped.size == (64, 64)
    assert snapped.mode == "RGB"


def test_compute_vertex_ao_bounds():
    """정점별 입체 그늘 값이 정점 수와 같고, 최대 강도(0.22) 범위 안에 있는지 확인합니다."""
    mesh = trimesh.creation.icosphere(subdivisions=2, radius=0.8)
    ao = _compute_vertex_ao(mesh, max_strength=0.22)
    assert ao.shape == (len(mesh.vertices),)
    assert float(ao.min()) >= 0.77
    assert float(ao.max()) <= 1.0 + 1e-6


def test_polish_glb_surface_roundtrip_with_ao_and_plinth():
    """모든 후처리 옵션을 켠 뒤에도 GLB로 다시 읽히고 받침대 · 골드 링이 합성되는지 확인합니다."""
    raw_glb = _make_textured_glb()
    pal = [[220.0, 130.0, 140.0], [40.0, 132.0, 135.0]]

    polished = polish_glb_surface(
        raw_glb,
        roughness=0.44,
        metallic=0.02,
        add_display_base=True,
        harmonize_backside=True,
        palette_lab=pal,
        chroma_scale=0.88,
        ao_shading=True,
    )
    assert len(polished) > 0

    scene = trimesh.load(io.BytesIO(polished), file_type="glb")
    assert isinstance(scene, trimesh.Scene)
    assert "figurine_plinth" in scene.geometry
    assert "figurine_gold_ring" in scene.geometry
