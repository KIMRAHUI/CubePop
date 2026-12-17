"""탭 02 스테이지용 Three.js 패키지 목업 스튜디오를 제공합니다.

페이지는 ``templates/package_mockup`` 아래의 작은 파일들로 나뉘며,
iframe ``srcdoc``가 상대 파일을 불러올 수 없기 때문에 여기서 하나의 독립 문서로 합칩니다.
"""

from __future__ import annotations

import json
from typing import Any, Dict

from .frame import wrap_in_iframe
from .templates import load_template, render

_TEMPLATE_ROOT = "package_mockup"

# 순서는 가독성을 위한 것이며, 모든 도우미는 함수 선언이 호이스팅됩니다.
_SCRIPT_PARTS = (
    "scene.js",
    "textures.js",
    "products/box.js",
    "products/tin.js",
    "products/cup.js",
    "products/bag.js",
    "products/perfume.js",
    "products/spray.js",
    "build.js",
    "controls.js",
)


def _assemble_document() -> str:
    """템플릿 조각을 하나의 독립 HTML 문서로 조합합니다."""
    script = "\n".join(load_template(f"{_TEMPLATE_ROOT}/{part}") for part in _SCRIPT_PARTS)
    return render(
        load_template(f"{_TEMPLATE_ROOT}/index.html"),
        style=load_template(f"{_TEMPLATE_ROOT}/style.css"),
        script=script,
    )


def build_package_mockup_html(config: Dict[str, Any], height: int = 600) -> str:
    """iframe으로 감싼 Three.js 고급 패키지 목업 스튜디오를 반환합니다."""
    doc = render(
        _assemble_document(),
        studio_bg=config.get("studio_bg", "#F6F3ED"),
        cfg_json=json.dumps(config, ensure_ascii=False),
    )
    return wrap_in_iframe(doc, height=height)
