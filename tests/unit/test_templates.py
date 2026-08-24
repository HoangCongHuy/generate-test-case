"""Cân bằng thẻ trong template Jinja.

Một thẻ `</div>` thừa không làm ứng dụng lỗi, chỉ làm bố cục tràn ra ngoài lưới — mắt
thường rất khó bắt, còn trình duyệt thì tự vá âm thầm. Rẻ nhất là đếm.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

TEMPLATE_DIR = Path("app/templates")
JINJA_BLOCK = re.compile(r"\{%.*?%\}|\{\{.*?\}\}|\{#.*?#\}|<!--.*?-->", re.S)
# Chỉ đếm thẻ khối quyết định bố cục. Thẻ nội tuyến (select, span, input…) hay nằm trong
# hai nhánh {% if %}/{% else %} nên đếm thô sẽ ra dương tính giả; div/table thì không.
STRUCTURAL_TAGS = {"div", "table", "thead", "tbody", "tr", "form"}
TAG = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)\b[^>]*?(/?)>")

TEMPLATES = sorted(TEMPLATE_DIR.rglob("*.html"))


@pytest.mark.parametrize("path", TEMPLATES, ids=lambda p: str(p.relative_to(TEMPLATE_DIR)))
def test_the_html_can_bang(path: Path) -> None:
    plain = JINJA_BLOCK.sub("", path.read_text(encoding="utf-8"))
    depth: dict[str, int] = {}
    for closing, name, self_closing in TAG.findall(plain):
        lowered = name.lower()
        if lowered not in STRUCTURAL_TAGS or self_closing:
            continue
        depth[lowered] = depth.get(lowered, 0) + (-1 if closing else 1)
        assert depth[lowered] >= 0, f"{path}: thừa </{lowered}>"

    unbalanced = {k: v for k, v in depth.items() if v != 0}
    assert not unbalanced, f"{path}: thẻ không cân bằng {unbalanced}"


def test_co_du_template() -> None:
    assert len(TEMPLATES) >= 20
