"""릴스 메인 피사체를 정지 이미지 누끼 또는 .GLB 모델의 360° 턴테이블로 준비합니다."""

from __future__ import annotations

import math

import numpy as np
from PIL import Image

def prepare_product_rgba(image_path: str, max_w: int, max_h: int) -> Image.Image:
    """CPU rembg로 깔끔한 제품·피규어 RGBA 누끼를 추출합니다."""
    import rembg

    img = Image.open(image_path).convert("RGBA")
    arr = np.array(img)
    has_alpha = float((arr[:, :, 3] < 25).mean()) > 0.04

    if not has_alpha:
        sess = rembg.new_session("u2net", providers=["CPUExecutionProvider"])
        img = rembg.remove(img.convert("RGB"), session=sess).convert("RGBA")
        arr = np.array(img)
        # 희미한 가장자리 헤일로를 제거합니다.
        arr[:, :, 3] = np.where(arr[:, :, 3] < 80, 0, arr[:, :, 3]).astype(np.uint8)
        img = Image.fromarray(arr, mode="RGBA")

    # 전경에 맞게 여백을 최소화하여 자릅니다.
    arr = np.array(img)
    ys, xs = np.where(arr[:, :, 3] > 20)
    if len(xs) > 10 and len(ys) > 10:
        img = img.crop((int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1))

    # 종횡비를 유지하며 크기를 조정합니다.
    w, h = img.size
    ratio = min(max_w / max(w, 1), max_h / max(h, 1))
    nw, nh = max(16, int(w * ratio)), max(16, int(h * ratio))
    return img.resize((nw, nh), Image.Resampling.LANCZOS)


def render_glb_turntable_frames(
    glb_path: str,
    n_keyframes: int = 36,
    size: int = 440,
) -> list[Image.Image]:
    """trimesh와 OpenCV를 사용하는 빠른 순수 Python 방식으로 .GLB 360° 턴테이블 RGBA 프레임을 렌더링합니다."""
    import cv2
    import trimesh

    scene = trimesh.load(glb_path, force="scene")
    meshes: list[tuple[np.ndarray, np.ndarray, np.ndarray]] = []  # (정점, 면, 면별 RGB uint8)

    # 변환된 모든 하위 메시에 대해 UV 텍스처 또는 PBR 계수의 면별 기본색을 수집합니다.
    for node_name in scene.graph.nodes_geometry:
        transform, geom_name = scene.graph[node_name]
        geom = scene.geometry.get(geom_name)
        if not isinstance(geom, trimesh.Trimesh) or len(geom.faces) == 0:
            continue

        verts = trimesh.transform_points(np.asarray(geom.vertices, dtype=np.float32), transform)
        faces = np.asarray(geom.faces, dtype=np.int32)
        n_f = len(faces)
        face_rgb = np.full((n_f, 3), 235, dtype=np.float32)

        vis = getattr(geom, "visual", None)
        mat = getattr(vis, "material", None) if vis is not None else None
        uv = getattr(vis, "uv", None) if vis is not None else None
        tex = getattr(mat, "baseColorTexture", None) if mat is not None else None

        if tex is not None and uv is not None and len(uv) == len(verts):
            tex_arr = np.asarray(tex.convert("RGB"), dtype=np.float32)
            th, tw = tex_arr.shape[:2]
            f_uv = uv[faces].mean(axis=1)
            tx = np.clip(np.round(f_uv[:, 0] * (tw - 1)).astype(np.int32), 0, tw - 1)
            ty = np.clip(np.round((1.0 - f_uv[:, 1]) * (th - 1)).astype(np.int32), 0, th - 1)
            face_rgb = tex_arr[ty, tx]
        elif vis is not None and getattr(vis, "kind", None) == "vertex":
            vc = getattr(vis, "vertex_colors", None)
            if vc is not None and len(vc) == len(verts):
                face_rgb = np.asarray(vc[:, :3], dtype=np.float32)[faces].mean(axis=1)
        elif mat is not None and getattr(mat, "baseColorFactor", None) is not None:
            bcf = np.asarray(mat.baseColorFactor, dtype=np.float32)[:3]
            if bcf.max() <= 1.01:
                bcf = bcf * 255.0
            face_rgb[:] = bcf

        meshes.append((verts, faces, face_rgb))

    if not meshes:
        return [Image.new("RGBA", (size, size), (0, 0, 0, 0))]

    # 빠른 렌더링을 위해 정점·면·색상 버퍼를 하나로 합칩니다.
    all_v, all_f, all_c = [], [], []
    v_offset = 0
    for v, f, c in meshes:
        all_v.append(v)
        all_f.append(f + v_offset)
        all_c.append(c)
        v_offset += len(v)

    V = np.vstack(all_v).astype(np.float32)
    F = np.vstack(all_f).astype(np.int32)
    C = np.vstack(all_c).astype(np.float32)

    # 정규화하고 중심을 맞춥니다.
    vmin, vmax = V.min(axis=0), V.max(axis=0)
    center = (vmin + vmax) * 0.5
    V = V - center
    extent = float(np.max(vmax - vmin))
    if extent > 1e-6:
        V = V / extent

    # 캔, 박스, 피규어의 입체감을 살리도록 제품을 살짝 아래로 12° 기울입니다.
    pitch = math.radians(12.0)
    cp, sp = math.cos(pitch), math.sin(pitch)
    Rx = np.array([[1.0, 0.0, 0.0], [0.0, cp, -sp], [0.0, sp, cp]], dtype=np.float32)

    # 스튜디오 방향성 키 라이트와 필 라이트를 설정합니다.
    key_dir = np.array([0.42, 0.58, 0.70], dtype=np.float32)
    key_dir /= np.linalg.norm(key_dir)
    fill_dir = np.array([-0.55, 0.25, 0.45], dtype=np.float32)
    fill_dir /= np.linalg.norm(fill_dir)

    frames: list[Image.Image] = []
    sc = size * 0.78
    half = size * 0.5

    for k in range(n_keyframes):
        yaw = (2.0 * math.pi * k) / float(n_keyframes)
        cy, sy = math.cos(yaw), math.sin(yaw)
        Ry = np.array([[cy, 0.0, sy], [0.0, 1.0, 0.0], [-sy, 0.0, cy]], dtype=np.float32)
        R = Rx @ Ry
        Vr = V @ R.T

        # 면 법선 벡터를 계산하고 후면을 제외합니다.
        v0 = Vr[F[:, 0]]
        v1 = Vr[F[:, 1]]
        v2 = Vr[F[:, 2]]
        fn = np.cross(v1 - v0, v2 - v0)
        fn_len = np.linalg.norm(fn, axis=1, keepdims=True)
        valid = (fn_len[:, 0] > 1e-8) & (fn[:, 2] > -0.05)

        idx = np.where(valid)[0]
        if len(idx) == 0:
            frames.append(Image.new("RGBA", (size, size), (0, 0, 0, 0)))
            continue

        # 평균 Z 위치에 따라 뒤에서 앞으로 정렬합니다.
        fz = (v0[idx, 2] + v1[idx, 2] + v2[idx, 2]) * (1.0 / 3.0)
        order = idx[np.argsort(fz)]

        nrm = fn[order] / np.maximum(fn_len[order], 1e-8)
        diff_key = np.clip(nrm @ key_dir, 0.0, 1.0)
        diff_fill = np.clip(nrm @ fill_dir, 0.0, 1.0)
        shade = 0.52 + 0.44 * diff_key + 0.16 * diff_fill
        cols = np.clip(C[order] * shade[:, None], 0, 255).astype(np.uint8)

        # 직교 투영된 X, Y 좌표를 픽셀 좌표로 변환합니다.
        pts_all = np.empty((len(order), 3, 2), dtype=np.int32)
        for ci, vi in enumerate((0, 1, 2)):
            p = Vr[F[order, vi]]
            pts_all[:, ci, 0] = np.round(p[:, 0] * sc + half).astype(np.int32)
            pts_all[:, ci, 1] = np.round(half - p[:, 1] * sc).astype(np.int32)

        rgb_buf = np.zeros((size, size, 3), dtype=np.uint8)
        alp_buf = np.zeros((size, size), dtype=np.uint8)

        for fi in range(len(order)):
            pts = pts_all[fi]
            c = cols[fi]
            cv2.fillConvexPoly(rgb_buf, pts, (int(c[0]), int(c[1]), int(c[2])))
            cv2.fillConvexPoly(alp_buf, pts, 255)

        # 가장자리 알파를 부드럽게 안티앨리어싱 처리합니다.
        alp_buf = cv2.GaussianBlur(alp_buf, (3, 3), 0.6)
        rgba = np.dstack([rgb_buf, alp_buf])
        frames.append(Image.fromarray(rgba, mode="RGBA"))

    return frames
