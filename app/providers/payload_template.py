"""Thay biến trong mẫu payload của hồ sơ tuỳ chỉnh (SRS FR-10.3, NFR-S10).

**Chỉ thay biến, không thực thi mã.** Không `eval`, không `format()`, không template
engine — chỉ thay chuỗi `{{ten_bien}}` bằng giá trị đã kiểm soát.
"""

from __future__ import annotations

import json
import re
from typing import Any

VARIABLE_RE = re.compile(r"\{\{\s*([a-z_]+)\s*\}\}")

KNOWN_VARIABLES = (
    "model",
    "system",
    "user",
    "json_schema",
    "images",
    "max_tokens",
    "temperature",
)


class TemplateError(ValueError):
    pass


def render(template: Any, values: dict[str, Any]) -> Any:
    """Duyệt cây JSON và thay biến.

    Nếu một chuỗi **chỉ chứa đúng một biến**, giá trị thay vào giữ nguyên kiểu (số, mảng,
    đối tượng). Nếu biến nằm lẫn trong văn bản thì ghép thành chuỗi.
    """
    if isinstance(template, dict):
        return {k: render(v, values) for k, v in template.items()}
    if isinstance(template, list):
        return [render(v, values) for v in template]
    if isinstance(template, str):
        return _render_string(template, values)
    return template


def _render_string(raw: str, values: dict[str, Any]) -> Any:
    matches = list(VARIABLE_RE.finditer(raw))
    if not matches:
        return raw

    only = matches[0]
    if len(matches) == 1 and only.group(0) == raw.strip():
        return values.get(only.group(1))

    def replace(match: re.Match[str]) -> str:
        value = values.get(match.group(1))
        if value is None:
            return ""
        if isinstance(value, str):
            return value
        return json.dumps(value, ensure_ascii=False)

    return VARIABLE_RE.sub(replace, raw)


def used_variables(template: Any) -> set[str]:
    return set(VARIABLE_RE.findall(json.dumps(template, ensure_ascii=False)))


def validate_template(template: Any) -> None:
    unknown = used_variables(template) - set(KNOWN_VARIABLES)
    if unknown:
        raise TemplateError(
            "Mẫu payload dùng biến không hợp lệ: "
            + ", ".join(sorted(unknown))
            + ". Biến dùng được: "
            + ", ".join(KNOWN_VARIABLES)
        )
