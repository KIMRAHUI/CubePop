"""SPAR3D 점 구름을 편집하는 Three.js iframe 화면을 구성합니다."""

from __future__ import annotations

import json

import numpy as np
import trimesh

from .frame import wrap_in_iframe
from .sculpture import _hud_palette
from .templates import load_template, render


def _display_points(points_xyz_rgb: np.ndarray) -> list[list[float]]:
    """SPAR3D 점 구름을 갤러리에서 바로 세워 보여줄 좌표로 변환합니다.

    SPAR3D는 메쉬를 glTF로 내보낼 때 R_y(90도) @ R_x(-90도) 회전을 적용하므로
    미리보기에도 같은 회전과 중심·크기 보정을 적용합니다. 편집기는 남길 점의 인덱스를
    반환하고, Python은 변경되지 않은 원본 배열에서 해당 점을 선택합니다.
    """
    arr = np.asarray(points_xyz_rgb, dtype=np.float32)
    if arr.ndim != 2 or arr.shape[1] < 6 or len(arr) == 0:
        return []

    rot_x = trimesh.transformations.rotation_matrix(np.radians(-90), [1, 0, 0])[:3, :3]
    rot_y = trimesh.transformations.rotation_matrix(np.radians(90), [0, 1, 0])[:3, :3]
    rot = (rot_y @ rot_x).astype(np.float32)

    xyz = arr[:, :3] @ rot.T
    pmin = xyz.min(axis=0)
    pmax = xyz.max(axis=0)
    xyz = xyz - (pmin + pmax) * 0.5
    extent = float(np.max(pmax - pmin))
    if extent > 1e-6:
        xyz = xyz * (1.8 / extent)

    rgb = np.clip(arr[:, 3:6], 0.0, 1.0)
    return [
        [
            round(float(xyz[i, 0]), 4),
            round(float(xyz[i, 1]), 4),
            round(float(xyz[i, 2]), 4),
            round(float(rgb[i, 0]), 3),
            round(float(rgb[i, 1]), 3),
            round(float(rgb[i, 2]), 3),
        ]
        for i in range(len(arr))
    ]


def build_pointcloud_editor_html(
    points_xyz_rgb: np.ndarray,
    bg_color: str = "#F6F3ED",
    height: int = 580,
) -> str:
    """SPAR3D 결과를 편집할 수 있는 Three.js 점 구름 편집기 iframe을 반환합니다."""
    palette = _hud_palette(bg_color)
    style_css = render(
        load_template("pointcloud_editor/style.css"),
        bg_color=bg_color,
        **palette,
    )
    editor_js = load_template("pointcloud_editor/editor.js")
    points_json = json.dumps(_display_points(points_xyz_rgb), separators=(",", ":"))

    doc = render(
        load_template("pointcloud_editor/index.html"),
        style_css=style_css,
        editor_js=editor_js,
        points_json=points_json,
    )
    return wrap_in_iframe(doc, height=height)
