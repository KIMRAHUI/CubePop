"""뷰어 페이지용 간단한 HTML 템플릿 로더입니다.

템플릿은 ``src/viewers/templates``에 있으며 ``{{name}}`` 자리표시자를 사용합니다.
치환은 정규식 한 번만 수행하므로 중괄호를 포함하는 값(JSON, data URL, JS)은
그대로 삽입되며 다시 치환되지 않습니다.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"
_PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")


@lru_cache(maxsize=None)
def load_template(relative_path: str) -> str:
    """템플릿 파일을 읽어 UTF-8 문자열로 반환합니다."""
    return (TEMPLATE_DIR / relative_path).read_text(encoding="utf-8")


def render(template: str, **values: object) -> str:
    """모든 ``{{name}}`` 자리표시자를 채우고 누락된 값은 오류로 처리합니다."""

    def _sub(match: re.Match[str]) -> str:
        """템플릿 자리표시자에 대응하는 값을 찾아 문자열로 변환합니다."""
        key = match.group(1)
        if key not in values:
            raise KeyError(f"Template placeholder '{{{{{key}}}}}' has no value")
        return str(values[key])

    return _PLACEHOLDER.sub(_sub, template)


def render_file(relative_path: str, **values: object) -> str:
    """템플릿 파일을 읽고 지정한 값으로 렌더링합니다."""
    return render(load_template(relative_path), **values)
