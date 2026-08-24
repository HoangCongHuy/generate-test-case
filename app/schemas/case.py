"""⭐ Trục xoay của toàn bộ hệ thống (SRS Phụ lục A, CODEBASE §4.1).

`CaseSet` vừa là đích cho mô hình (sinh ra json_schema gửi kèm), vừa là bộ lọc kiểm tra
khi nhận về, vừa là nguồn cho lưới và cho Excel. Sửa lược đồ ở đây là sửa cả bốn chỗ
cùng lúc.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

CASE_CODE_RE = re.compile(r"^TC-[A-H]\d+$")

Group = Literal["A", "B", "C", "D", "E", "F", "G", "H"]
CaseType = Literal["normal", "abnormal", "boundary"]
Priority = Literal["Cao", "Trung bình", "Thấp"]

GROUP_NAMES: dict[str, str] = {
    "A": "Hiển thị và chế độ màn hình",
    "B": "Kiểm tra dữ liệu từng trường",
    "C": "Liên động giữa các trường",
    "D": "Nhánh nghiệp vụ",
    "E": "Lưu thành công",
    "F": "Phân quyền và phân miền",
    "G": "Chặn phía server",
    "H": "Ảnh hưởng chéo",
}
REQUIRED_GROUPS = ("E", "F", "G")  # SRS FR-6.9 — thiếu thì cảnh báo đỏ
UNKNOWN = "(chưa xác định — cần đối chiếu)"


class SkippedGroup(BaseModel):
    group: Group
    reason: str = Field(description="Vì sao tài liệu không đủ dữ kiện cho nhóm này")


class ErrorMessage(BaseModel):
    field: str
    message: str


class TestCase(BaseModel):
    code: str = Field(description="Mã case, dạng TC-<nhóm><số thứ tự trong nhóm>, ví dụ TC-G2")
    group: Group
    group_name: str = ""
    title: str
    precondition: str = ""
    steps: list[str] = Field(default_factory=list)
    data: str = ""
    expected: str
    case_type: CaseType = "normal"
    priority: Priority = "Trung bình"

    @field_validator("code")
    @classmethod
    def _check_code(cls, v: str) -> str:
        v = v.strip().upper()
        if not CASE_CODE_RE.match(v):
            raise ValueError(f"Mã case '{v}' không đúng dạng TC-<A..H><số>")
        return v

    @field_validator("group_name")
    @classmethod
    def _default_group_name(cls, v: str) -> str:
        return v.strip()

    def model_post_init(self, _ctx: Any) -> None:
        if not self.group_name:
            object.__setattr__(self, "group_name", GROUP_NAMES.get(self.group, ""))


class CaseSet(BaseModel):
    screen_name: str
    ticket: str | None = None
    general_preconditions: list[str] = Field(default_factory=list)
    skipped_groups: list[SkippedGroup] = Field(default_factory=list)
    error_messages: list[ErrorMessage] = Field(default_factory=list)
    cases: list[TestCase] = Field(default_factory=list)

    def covered_groups(self) -> set[str]:
        return {c.group for c in self.cases}

    def missing_required_groups(self) -> list[str]:
        """Nhóm bắt buộc không có case nào — dải cảnh báo đỏ trên UI-03."""
        covered = self.covered_groups()
        return [g for g in REQUIRED_GROUPS if g not in covered]

    def renumber(self) -> None:
        """Đánh lại mã case theo nhóm, giữ nguyên thứ tự hiện tại."""
        counters: dict[str, int] = {}
        for case in self.cases:
            counters[case.group] = counters.get(case.group, 0) + 1
            case.code = f"TC-{case.group}{counters[case.group]}"


def caseset_json_schema() -> dict[str, Any]:
    """Lược đồ gửi kèm cho nhà cung cấp có cơ chế ép JSON.

    Làm phẳng `$defs` vì một số nhà cung cấp không chấp nhận tham chiếu lồng nhau.
    """
    schema = CaseSet.model_json_schema()
    return _inline_refs(schema)


def _inline_refs(schema: dict[str, Any]) -> dict[str, Any]:
    defs = schema.pop("$defs", {})

    def walk(node: Any) -> Any:
        if isinstance(node, dict):
            ref = node.get("$ref")
            if isinstance(ref, str) and ref.startswith("#/$defs/"):
                target = defs.get(ref.split("/")[-1], {})
                merged = {k: v for k, v in node.items() if k != "$ref"}
                return walk({**target, **merged})
            return {k: walk(v) for k, v in node.items()}
        if isinstance(node, list):
            return [walk(v) for v in node]
        return node

    return walk(schema)
