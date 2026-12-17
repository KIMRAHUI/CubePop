"""피규어의 표면을 보정하고 PBR 재질과 전시용 받침대를 적용합니다."""

from __future__ import annotations

import io
import logging
from typing import Optional

import cv2
import numpy as np
import trimesh
from PIL import Image

logger = logging.getLogger("cubepop.mesh")


def _lift_texture_shadows(tex_img: Image.Image, shadow_lift: float = 0.45) -> Image.Image:
    """텍스처의 어두운 그림자를 밝히고 선명한 색상을 보존하면서 초록 반사광을 줄입니다."""
    if shadow_lift <= 0.001:
        return tex_img
    has_alpha = tex_img.mode in ("RGBA", "LA")
    rgba = tex_img.convert("RGBA")
    arr = np.array(rgba, dtype=np.float32)
    rgb = arr[:, :, :3] / 255.0

    # 픽셀별 밝기와 채도를 계산합니다.
    luma = 0.299 * rgb[:, :, 0] + 0.587 * rgb[:, :, 1] + 0.114 * rgb[:, :, 2]
    c_max = rgb.max(axis=2)
    c_min = rgb.min(axis=2)
    sat = (c_max - c_min) / np.maximum(c_max, 1e-5)

    # 주황색 부리와 발, 선명한 옷 색상 및 매우 어두운 눈동자가 변하지 않도록 보호합니다.
    vivid_protect = np.clip(1.0 - (sat - 0.35) * 2.2, 0.25, 1.0)
    eye_protect = np.clip((luma - 0.06) / 0.10, 0.0, 1.0)

    # 바닥면과 뒷면의 어두운 영역을 부드럽게 밝힙니다.
    dark_weight = (np.clip(1.0 - luma, 0.0, 1.0) ** 1.45) * eye_protect
    lift = dark_weight[:, :, None] * float(shadow_lift) * 0.78 * vivid_protect[:, :, None]
    rgb_lifted = np.clip(rgb + lift * (1.0 - rgb), 0.0, 1.0)

    # 그림자에서 초록색이 두드러지는 경우 녹색 계열의 바닥 반사광을 중화합니다.
    green_excess = np.clip(rgb_lifted[:, :, 1] - np.maximum(rgb_lifted[:, :, 0], rgb_lifted[:, :, 2]), 0.0, 1.0)
    spill_mask = np.clip(green_excess * 4.0, 0.0, 1.0) * np.clip(1.0 - luma, 0.0, 1.0) * float(shadow_lift)
    neutral = (0.299 * rgb_lifted[:, :, 0] + 0.587 * rgb_lifted[:, :, 1] + 0.114 * rgb_lifted[:, :, 2])[:, :, None]
    rgb_out = rgb_lifted * (1.0 - spill_mask[:, :, None] * 0.85) + neutral * (spill_mask[:, :, None] * 0.85)

    arr[:, :, :3] = np.clip(rgb_out * 255.0, 0, 255)
    out = Image.fromarray(arr.astype(np.uint8), mode="RGBA")
    return out if has_alpha else out.convert("RGB")


def _lift_vertex_colors(vc: np.ndarray, shadow_lift: float = 0.45) -> np.ndarray:
    """정점 색상의 어두운 부분을 밝히고 초록 반사광을 완화합니다."""
    if shadow_lift <= 0.001 or vc is None or len(vc) == 0:
        return vc
    arr = vc.astype(np.float32).copy()
    rgb = arr[:, :3] / 255.0

    luma = 0.299 * rgb[:, 0] + 0.587 * rgb[:, 1] + 0.114 * rgb[:, 2]
    c_max = rgb.max(axis=1)
    c_min = rgb.min(axis=1)
    sat = (c_max - c_min) / np.maximum(c_max, 1e-5)

    vivid_protect = np.clip(1.0 - (sat - 0.35) * 2.2, 0.25, 1.0)
    eye_protect = np.clip((luma - 0.06) / 0.10, 0.0, 1.0)
    dark_weight = (np.clip(1.0 - luma, 0.0, 1.0) ** 1.45) * eye_protect
    lift = dark_weight[:, None] * float(shadow_lift) * 0.72 * vivid_protect[:, None]
    rgb_lifted = np.clip(rgb + lift * (1.0 - rgb), 0.0, 1.0)

    green_excess = np.clip(rgb_lifted[:, 1] - np.maximum(rgb_lifted[:, 0], rgb_lifted[:, 2]), 0.0, 1.0)
    spill = np.clip(green_excess * 4.0, 0.0, 1.0) * np.clip(1.0 - luma, 0.0, 1.0) * float(shadow_lift)
    neutral = (0.299 * rgb_lifted[:, 0] + 0.587 * rgb_lifted[:, 1] + 0.114 * rgb_lifted[:, 2])[:, None]
    rgb_out = rgb_lifted * (1.0 - spill[:, None] * 0.85) + neutral * (spill[:, None] * 0.85)

    arr[:, :3] = np.clip(rgb_out * 255.0, 0, 255)
    return arr.astype(np.uint8)


def _build_figurine_plinth(bounds: np.ndarray) -> tuple[trimesh.Trimesh, trimesh.Trimesh]:
    """피규어의 경계에 맞춰 아이보리 받침대와 샴페인 골드 장식 링을 생성합니다."""
    bmin, bmax = bounds[0], bounds[1]
    ext = bmax - bmin
    cx = float((bmin[0] + bmax[0]) * 0.5)
    cz = float((bmin[2] + bmax[2]) * 0.5)
    min_y = float(bmin[1])
    height = float(max(ext[1], 0.5))
    radius = float(max(ext[0], ext[2], 0.4) * 0.58)

    # 기본 Z축 방향의 원기둥을 Y축 위쪽 방향으로 회전합니다.
    rot_x90 = trimesh.transformations.rotation_matrix(np.pi * 0.5, [1.0, 0.0, 0.0])

    # 첫 번째 층: 피규어 발이 살짝 들어가도록 배치하는 따뜻한 아이보리 받침대입니다.
    plinth_h = height * 0.068
    plinth = trimesh.creation.cylinder(radius=radius, height=plinth_h, sections=64)
    plinth.apply_transform(rot_x90)
    plinth.apply_translation([cx, min_y - plinth_h * 0.44, cz])
    plinth.visual = trimesh.visual.TextureVisuals(
        material=trimesh.visual.material.PBRMaterial(
            baseColorFactor=[245, 241, 234, 255],
            roughnessFactor=0.36,
            metallicFactor=0.04,
        )
    )

    # 두 번째 층: 받침대 아래쪽을 장식하는 샴페인 골드 링입니다.
    ring_h = height * 0.020
    ring = trimesh.creation.cylinder(radius=radius * 1.04, height=ring_h, sections=64)
    ring.apply_transform(rot_x90)
    ring.apply_translation([cx, min_y - plinth_h * 0.94 - ring_h * 0.35, cz])
    ring.visual = trimesh.visual.TextureVisuals(
        material=trimesh.visual.material.PBRMaterial(
            baseColorFactor=[197, 164, 103, 255],
            roughnessFactor=0.26,
            metallicFactor=0.78,
        )
    )
    return plinth, ring


def extract_palette_lab(rgba: Image.Image, k: int = 12, min_share: float = 0.003) -> Optional[list[list[float]]]:
    """불투명한 피사체 픽셀에서 입력 사진의 주요 단색 팔레트를 Lab 색 공간으로 추출합니다.

    아트토이 PVC 피규어는 몇 가지 단색으로 칠해지는 경우가 많아 입력 사진의 팔레트를
    생성된 텍스처를 보정하는 기준으로 사용할 수 있습니다.
    """
    a = np.asarray(rgba.convert("RGBA"))
    px = a[a[..., 3] > 200][:, :3]
    if len(px) < 500:
        return None
    if len(px) > 60000:
        px = px[np.random.default_rng(0).choice(len(px), 60000, replace=False)]
    lab = cv2.cvtColor(px.reshape(-1, 1, 3).astype(np.uint8), cv2.COLOR_RGB2LAB).reshape(-1, 3).astype(np.float32)
    k = min(k, len(lab))
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 50, 0.5)
    _, labels, centers = cv2.kmeans(lab, k, None, crit, 3, cv2.KMEANS_PP_CENTERS)
    share = np.bincount(labels.ravel(), minlength=k) / len(labels)

    palette: list[np.ndarray] = []
    for idx in np.argsort(-share):
        if share[idx] < min_share:
            continue
        c = centers[idx]
        # 작고 채도가 낮은 흰색 계열 군집은 도색보다 반사광일 가능성이 높습니다.
        chroma = float(np.hypot(c[1] - 128, c[2] - 128))
        if c[0] > 230 and chroma < 10 and share[idx] < 0.05:
            continue
        # 조명 차이로 생긴 같은 도색의 음영을 주요 색상에 합칩니다.
        if all(np.linalg.norm(c - p) > 20 for p in palette):
            palette.append(c)
    return [p.tolist() for p in palette] if palette else None


def _snap_texture_to_palette(
    texture: Image.Image,
    palette_lab: list[list[float]],
    chroma_scale: float = 0.88,
) -> Image.Image:
    """계단 현상을 만들지 않으면서 텍셀 색상을 입력 사진의 팔레트에 부드럽게 맞춥니다.

    가장 가까운 색상으로 단순 치환하지 않고 Lab 색 공간에서 가우스 가중치로 혼합합니다.
    파스텔·크림색의 명암과 볼의 홍조를 부드럽게 유지하면서 색상 틀어짐과 점 노이즈를 줄입니다.
    ``chroma_scale``이 1.0보다 작으면 채도를 중립 색상 쪽으로 낮추고, 1.0이면 팔레트 채도를 유지합니다.
    """
    pal = np.asarray(palette_lab, dtype=np.float32)
    rgb = np.asarray(texture.convert("RGB"))
    used = rgb.sum(-1) > 0
    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB).astype(np.float32)

    # 가장자리를 보존하며 미리 부드럽게 처리해 눈과 윤곽을 선명하게 유지하고 텍스처 잡음을 줄입니다.
    smooth_lab = np.empty_like(lab)
    for ch, sc in ((0, 14.0), (1, 10.0), (2, 10.0)):
        smooth_lab[..., ch] = cv2.bilateralFilter(lab[..., ch], d=7, sigmaColor=sc, sigmaSpace=14.0)

    weights = np.array([0.45, 1.0, 1.0], dtype=np.float32)
    dists = np.stack(
        [(((smooth_lab - c) * weights) ** 2).sum(-1) for c in pal],
        axis=-1,
    )  # 배열의 크기는 (높이, 너비, 팔레트 색상 수)입니다.

    # Lab 색 공간에서 시그마 14의 가우스 가중치를 사용해 얼룩 경계가 날카롭게 끊기지 않도록 합니다.
    inv_2sigma2 = 1.0 / (2.0 * (14.0 ** 2))
    d_min = dists.min(axis=-1, keepdims=True)
    w = np.exp(-np.clip((dists - d_min) * inv_2sigma2, 0.0, 40.0))
    w_sum = np.maximum(w.sum(axis=-1, keepdims=True), 1e-6)
    soft_pal = np.tensordot(w / w_sum, pal, axes=([-1], [0])).astype(np.float32)

    # 원래 명도(L)의 부드러운 음영은 유지하면서 색상(a, b)을 팔레트 쪽으로 부드럽게 옮깁니다.
    blended = smooth_lab.copy()
    blended[..., 0] = 0.55 * smooth_lab[..., 0] + 0.45 * soft_pal[..., 0]
    blended[..., 1] = 0.35 * smooth_lab[..., 1] + 0.65 * soft_pal[..., 1]
    blended[..., 2] = 0.35 * smooth_lab[..., 2] + 0.65 * soft_pal[..., 2]

    c_scale = float(chroma_scale)
    if abs(c_scale - 1.0) > 1e-4:
        blended[..., 1] = np.clip(128.0 + (blended[..., 1] - 128.0) * c_scale, 0.0, 255.0)
        blended[..., 2] = np.clip(128.0 + (blended[..., 2] - 128.0) * c_scale, 0.0, 255.0)

    out = cv2.cvtColor(np.clip(blended, 0, 255).astype(np.uint8), cv2.COLOR_LAB2RGB)
    out[~used] = rgb[~used]  # UV 패딩 영역은 원본 그대로 유지합니다.
    return Image.fromarray(out)


def _compute_vertex_ao(geom: trimesh.Trimesh, max_strength: float = 0.22) -> np.ndarray:
    """메쉬 정점마다 여러 크기의 주변 형상을 반영한 기하학적 앰비언트 오클루전을 계산합니다.

    두 가지 KD 트리 이웃 범위로 미세한 주름과 중간 크기의 오목한 부분을 찾습니다.
    pyembree 없이도 정점 1만 5천~3만 개의 피규어 메쉬를 약 0.15~0.35초 안에 처리합니다.
    """
    from scipy.spatial import cKDTree

    verts = np.asarray(geom.vertices, dtype=np.float32)
    normals = np.asarray(geom.vertex_normals, dtype=np.float32)
    n_verts = len(verts)
    if n_verts < 32 or len(normals) != n_verts:
        return np.ones(n_verts, dtype=np.float32)

    scale = float(np.max(geom.extents)) if geom.extents is not None else 1.0
    if scale < 1e-6:
        return np.ones(n_verts, dtype=np.float32)

    # 가까운 이웃을 사용해 미세한 주름의 가림 정도를 계산합니다.
    k_fine = min(20, n_verts)
    tree_full = cKDTree(verts)
    dists_f, idx_f = tree_full.query(verts, k=k_fine, workers=-1)
    diff_f = verts[idx_f[:, 1:]] - verts[:, None, :]
    r_f = np.maximum(dists_f[:, 1:], 1e-5)
    elev_f = np.clip(np.einsum("ijk,ik->ij", diff_f, normals) / r_f, 0.0, 1.0)
    falloff_f = 1.0 / (1.0 + (r_f / (scale * 0.06)) ** 2)
    occ_fine = (elev_f * falloff_f).mean(axis=1)

    # 균일하게 추린 점으로 턱, 목, 겨드랑이처럼 중간 크기의 오목한 부분을 계산합니다.
    sub_n = min(2500, n_verts)
    sub_idx = np.linspace(0, n_verts - 1, sub_n, dtype=np.int32)
    sub_verts = verts[sub_idx]
    k_med = min(36, sub_n)
    tree_sub = cKDTree(sub_verts)
    dists_m, idx_m = tree_sub.query(verts, k=k_med, workers=-1)
    diff_m = sub_verts[idx_m[:, 1:]] - verts[:, None, :]
    r_m = np.maximum(dists_m[:, 1:], 1e-5)
    elev_m = np.clip(np.einsum("ijk,ik->ij", diff_m, normals) / r_m, 0.0, 1.0)
    falloff_m = 1.0 / (1.0 + (r_m / (scale * 0.22)) ** 2)
    occ_med = (elev_m * falloff_m).mean(axis=1)

    occ = np.clip((0.55 * occ_fine + 0.45 * occ_med) * 2.4, 0.0, 1.0).astype(np.float32)

    # 메쉬 모서리를 따라 오클루전을 부드럽게 해 음영이 면 단위로 끊기지 않도록 합니다.
    edges = geom.edges_unique
    if len(edges) > 0:
        for _ in range(2):
            acc = occ.copy()
            cnt = np.ones(n_verts, dtype=np.float32)
            np.add.at(acc, edges[:, 0], occ[edges[:, 1]])
            np.add.at(cnt, edges[:, 0], 1.0)
            np.add.at(acc, edges[:, 1], occ[edges[:, 0]])
            np.add.at(cnt, edges[:, 1], 1.0)
            occ = acc / cnt

    strength = float(np.clip(max_strength, 0.0, 0.25))
    return (1.0 - strength * occ).astype(np.float32)


def _apply_ao_to_texture(geom: trimesh.Trimesh, texture: Image.Image, ao_vertex: np.ndarray) -> Image.Image:
    """UV 경계에 어두운 자국이 생기지 않도록 정점별 오클루전을 텍스처에 부드럽게 적용합니다."""
    uv = getattr(geom.visual, "uv", None)
    if uv is None or len(uv) != len(geom.vertices) or len(ao_vertex) != len(geom.vertices):
        return texture

    tex = np.asarray(texture.convert("RGB"), dtype=np.float32)
    th, tw = tex.shape[:2]
    map_size = 256

    uv_arr = np.asarray(uv, dtype=np.float32)
    px = np.stack([uv_arr[:, 0] * (map_size - 1), (1.0 - uv_arr[:, 1]) * (map_size - 1)], axis=-1)
    faces = np.asarray(geom.faces)
    tris = np.round(px[faces]).astype(np.int32)
    face_ao = ao_vertex[faces].mean(axis=1)

    ao_small = np.ones((map_size, map_size), dtype=np.float32)
    covered = np.zeros((map_size, map_size), dtype=np.uint8)
    for tri, val in zip(tris, face_ao):
        cv2.fillConvexPoly(ao_small, tri, float(val))
        cv2.fillConvexPoly(covered, tri, 255)

    # 흐리기 전에 UV 섬 바깥으로 오클루전 값을 조금 확장해 경계에 어두운 번짐이 생기지 않게 합니다.
    ao_u8 = np.clip(ao_small * 255.0, 0, 255).astype(np.uint8)
    dilated = cv2.inpaint(ao_u8, (covered == 0).astype(np.uint8), 3, cv2.INPAINT_TELEA)
    ao_smooth = cv2.GaussianBlur(dilated.astype(np.float32) / 255.0, (0, 0), 1.8)
    ao_full = cv2.resize(ao_smooth, (tw, th), interpolation=cv2.INTER_LINEAR)

    shaded = np.clip(tex * ao_full[:, :, None], 0.0, 255.0).astype(np.uint8)
    return Image.fromarray(shaded)


# SF3D가 내보내는 glTF 좌표계에서 입력 사진은 메쉬의 -Z 방향을 바라봅니다.
_SF3D_FRONT_DIR = np.array([0.0, 0.0, -1.0])


def _harmonize_backside_texture(geom: trimesh.Trimesh, texture: Image.Image) -> Image.Image:
    """뒷면 텍셀에 남은 탁하고 어두운 몸체 색을 정면의 주요 색상에 맞춰 보정합니다.

    SF3D는 정면 사진만 입력받기 때문에 뒷면을 몸체의 어둡고 채도 낮은 색으로 채우는 경우가
    있습니다. 정면 텍셀에서 주요 몸체 색상을 찾고 같은 계열이면서 더 어두운 뒷면 색을
    그 색상에 가깝게 조정합니다. 눈, 귀 끝, 윤곽선처럼 검정이나 회색에 가까운 부분은 유지합니다.
    """
    uv = getattr(geom.visual, "uv", None)
    if uv is None or len(uv) != len(geom.vertices):
        return texture

    tex = np.asarray(texture.convert("RGB"))
    th, tw = tex.shape[:2]
    uv = np.asarray(uv, dtype=np.float32)
    px = np.stack([uv[:, 0] * (tw - 1), (1.0 - uv[:, 1]) * (th - 1)], axis=-1)
    tris = np.round(px[np.asarray(geom.faces)]).astype(np.int32)

    facing = np.asarray(geom.face_normals) @ _SF3D_FRONT_DIR
    back = np.zeros((th, tw), np.uint8)
    front = np.zeros((th, tw), np.uint8)
    for mask, sel in ((back, facing < -0.15), (front, facing > 0.35)):
        for tri in tris[sel]:
            cv2.fillConvexPoly(mask, tri, 255)

    hsv = cv2.cvtColor(tex, cv2.COLOR_RGB2HSV).astype(np.float32)  # 색조(H)는 0~180 범위입니다.
    H, S, V = hsv[..., 0], hsv[..., 1] / 255.0, hsv[..., 2] / 255.0

    body = (front > 0) & (S > 0.25) & (V > 0.35)
    if body.sum() < 200:
        return texture
    hist = np.convolve(np.bincount(H[body].astype(int), minlength=181), np.ones(7), "same")
    h0 = int(np.argmax(hist))
    dh = np.minimum(np.abs(H - h0), 180 - np.abs(H - h0))
    ref = body & (dh < 10)
    ref_s, ref_v = float(np.median(S[ref])), float(np.median(V[ref]))

    eligible = (back > 0) & (dh < 25) & (V > 0.20) & (S > 0.15)
    muddy = eligible & (dh < 18) & (V < ref_v * 0.72)
    if not muddy.any():
        return texture
    m = cv2.GaussianBlur(muddy.astype(np.float32), (0, 0), 3) * eligible
    m = np.clip(m * 1.4, 0.0, 1.0)

    shade = np.clip(V / max(ref_v, 1e-3), 0.0, 1.0) ** 0.5  # 입체감을 위한 명암을 일부 유지합니다.
    out = hsv.copy()
    out[..., 0] = H * (1 - m) + h0 * m
    out[..., 1] = (S * (1 - m) + ref_s * m) * 255.0
    out[..., 2] = (V * (1 - m) + ref_v * (0.82 + 0.18 * shade) * m) * 255.0
    rgb = cv2.cvtColor(np.clip(out, 0, 255).astype(np.uint8), cv2.COLOR_HSV2RGB)
    return Image.fromarray(rgb)


def polish_glb_surface(
    glb_bytes: bytes,
    shadow_lift: float = 0.0,
    roughness: float = 0.84,
    metallic: float = 0.0,
    remove_noisy_normal: bool = True,
    add_display_base: bool = False,
    harmonize_backside: bool = False,
    palette_lab: Optional[list[list[float]]] = None,
    chroma_scale: float = 0.88,
    ao_shading: bool = False,
) -> bytes:
    """GLB의 색상과 PBR 재질을 보정하고, 선택적으로 피규어 전시용 받침대를 추가합니다."""
    loaded = trimesh.load(io.BytesIO(glb_bytes), file_type="glb")

    if isinstance(loaded, trimesh.Scene):
        geoms = list(loaded.geometry.items())
    elif isinstance(loaded, trimesh.Trimesh):
        geoms = [("mesh", loaded)]
    else:
        return glb_bytes

    for _, geom in geoms:
        if not isinstance(geom, trimesh.Trimesh):
            continue

        # 정점 색상을 사용하는 메쉬의 색상과 재질을 보정합니다.
        if getattr(geom.visual, "kind", None) == "vertex":
            vc = getattr(geom.visual, "vertex_colors", None)
            if vc is not None and len(vc) > 0:
                vc_out = _lift_vertex_colors(vc, shadow_lift=shadow_lift)
                if ao_shading:
                    try:
                        ao_v = _compute_vertex_ao(geom, max_strength=0.22)
                        arr = vc_out.astype(np.float32)
                        arr[:, :3] = np.clip(arr[:, :3] * ao_v[:, None], 0.0, 255.0)
                        vc_out = arr.astype(np.uint8)
                    except Exception as exc:
                        logger.warning("Vertex AO shading failed: %s", exc)
                geom.visual.vertex_colors = vc_out
            try:
                geom.visual.material = trimesh.visual.material.PBRMaterial(
                    roughnessFactor=float(roughness),
                    metallicFactor=float(metallic),
                    doubleSided=True,
                )
            except Exception as exc:
                logger.warning("PBR material assignment failed: %s", exc)
            continue

        # SF3D/SPAR3D처럼 UV 텍스처를 사용하는 메쉬의 텍스처와 재질을 보정합니다.
        mat = getattr(geom.visual, "material", None)
        if mat is not None:
            if palette_lab and getattr(mat, "baseColorTexture", None) is not None:
                try:
                    mat.baseColorTexture = _snap_texture_to_palette(
                        mat.baseColorTexture, palette_lab, chroma_scale=float(chroma_scale)
                    )
                except Exception as exc:
                    logger.warning("Palette colour snapping failed: %s", exc)
            if harmonize_backside and getattr(mat, "baseColorTexture", None) is not None:
                try:
                    mat.baseColorTexture = _harmonize_backside_texture(geom, mat.baseColorTexture)
                except Exception as exc:
                    logger.warning("Backside colour harmonization failed: %s", exc)
            if hasattr(mat, "baseColorTexture") and mat.baseColorTexture is not None:
                try:
                    mat.baseColorTexture = _lift_texture_shadows(
                        mat.baseColorTexture, shadow_lift=shadow_lift
                    )
                except Exception as exc:
                    logger.warning("Texture shadow lift failed: %s", exc)
            if ao_shading and getattr(mat, "baseColorTexture", None) is not None:
                try:
                    ao_v = _compute_vertex_ao(geom, max_strength=0.22)
                    mat.baseColorTexture = _apply_ao_to_texture(geom, mat.baseColorTexture, ao_v)
                except Exception as exc:
                    logger.warning("Texture AO shading failed: %s", exc)
            # 무광·새틴 피규어에 거친 하이라이트가 생기지 않도록 예측된 노멀 맵을 제거합니다.
            if remove_noisy_normal and hasattr(mat, "normalTexture"):
                mat.normalTexture = None
            if hasattr(mat, "roughnessFactor"):
                mat.roughnessFactor = float(roughness)
            if hasattr(mat, "metallicFactor"):
                mat.metallicFactor = float(metallic)
            if hasattr(mat, "doubleSided"):
                mat.doubleSided = True

    if add_display_base:
        try:
            scene = loaded if isinstance(loaded, trimesh.Scene) else trimesh.Scene({"figurine": loaded})
            bounds = scene.bounds
            if bounds is not None and np.all(np.isfinite(bounds)):
                plinth, ring = _build_figurine_plinth(bounds)
                scene.add_geometry(plinth, node_name="figurine_plinth", geom_name="figurine_plinth")
                scene.add_geometry(ring, node_name="figurine_gold_ring", geom_name="figurine_gold_ring")
            loaded = scene
        except Exception as exc:
            logger.warning("Display plinth could not be added: %s", exc)

    out_buf = io.BytesIO()
    loaded.export(out_buf, file_type="glb")
    return out_buf.getvalue()
