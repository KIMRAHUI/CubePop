"""위저드 단계 표시, 제목, 탐색 버튼과 상태 배너에 사용하는 Gradio 구성 요소입니다."""

from __future__ import annotations

from functools import partial
from typing import Optional, Sequence

import gradio as gr


# ---------------------------------------------------------------------------
# HTML 조각
# ---------------------------------------------------------------------------
def build_stepper_html(active_step: int, labels: Sequence[str]) -> str:
    """현재 단계와 완료 상태를 표시하는 위저드 진행 표시 HTML을 만듭니다."""
    items = []
    for idx, label in enumerate(labels, start=1):
        cls = "active" if idx == active_step else ("done" if idx < active_step else "")
        items.append(f'<div class="wizard-step {cls}">{label}</div>')
    return f'<div class="wizard-stepper">{"".join(items)}</div>'


def step_header(eyebrow: str, title: str, subtitle: Optional[str] = None) -> gr.HTML:
    """각 위저드 단계 위쪽에 보조 제목, 세리프 제목과 선택적 설명을 표시합니다."""
    html = f"""
    <div class="atelier-eyebrow">{eyebrow}</div>
    <h2 class="atelier-title">{title}</h2>
    """
    if subtitle:
        html += f"""<p class="atelier-subtitle">
      {subtitle}
    </p>
    """
    return gr.HTML(html)


def status_ok(title: str, body: str) -> str:
    """완료 상태를 나타내는 HTML 배너를 반환합니다."""
    return f'<div class="maison-status"><strong>{title}</strong> · {body}</div>'


def status_error(body: str, title: Optional[str] = None) -> str:
    """오류 내용을 표시하는 HTML 배너를 반환합니다."""
    prefix = f"<strong>{title}</strong> · " if title else ""
    return f'<div class="maison-status error">{prefix}{body}</div>'


# ---------------------------------------------------------------------------
# 버튼
# ---------------------------------------------------------------------------
def primary_button(label: str, **kwargs) -> gr.Button:
    """주요 작업에 사용하는 기본 스타일 버튼을 만듭니다."""
    return gr.Button(label, variant="primary", elem_classes=["maison-cta-primary"], **kwargs)


def secondary_button(label: str, **kwargs) -> gr.Button:
    """보조 작업에 사용하는 버튼을 만듭니다."""
    return gr.Button(label, variant="secondary", elem_classes=["maison-cta-secondary"], **kwargs)


def nav_row() -> gr.Row:
    """위저드 단계 이동 버튼을 담을 행을 만듭니다."""
    return gr.Row(elem_classes=["wizard-nav-row"])


def wizard_step_body(visible: bool) -> gr.Column:
    """표시 여부를 지정할 수 있는 위저드 단계 콘텐츠 영역을 만듭니다."""
    return gr.Column(visible=visible, elem_classes=["wizard-step-body"])


# ---------------------------------------------------------------------------
# 3단계 위저드 탐색
# ---------------------------------------------------------------------------
def wire_wizard(
    stepper: gr.HTML,
    steps: Sequence[gr.Column],
    labels: Sequence[str],
    transitions: Sequence[tuple[gr.Button, int]],
) -> None:
    """이동 버튼을 단계 화면과 연결하고 진행 표시를 함께 갱신합니다."""
    outputs = [stepper, *steps]

    def go(step_num: int):
        """선택한 단계만 표시하고 진행 표시 상태를 갱신합니다."""
        return (
            build_stepper_html(step_num, labels),
            *(gr.update(visible=(step_num == idx)) for idx in range(1, len(steps) + 1)),
        )

    for button, target in transitions:
        button.click(fn=partial(go, target), outputs=outputs)
