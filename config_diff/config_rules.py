"""Tập trung mọi rule về lọc/bỏ qua trường và khóa list đặc biệt.

Chỉnh ở ĐÂY để audit dễ, không hardcode rải rác trong code.
"""

import re

# --- Trường nhạy cảm/biến động: BỎ QUA khi so sánh -------------------------

# So khớp theo tên leaf (không phân biệt hoa/thường).
IGNORE_KEYS = {
    "public-key",
    "private-key",
    "hidden-private-key",
    "certificate",
    "cert",
    "ca-cert",
    "ca-certs",
    "passphrase",
    "secret",
    "password",
    "private-key-format",
    "public-key-format",
}

# BỎ QUA nếu path chứa một trong các chuỗi này (cả nhánh certificate/keystore).
IGNORE_PATH_SUBSTR = [
    "ietf-keystore:keystore",
    "internal-certificatestore",
    "ericsson-certm",
    "certm",
]

# Giá trị dạng timestamp -> thay bằng placeholder để không tính là khác biệt.
IGNORE_VALUE_PATTERNS = [
    re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}"),  # ISO datetime
    re.compile(r"^\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2}"),  # 'YYYY-MM-DD HH:MM:SS'
]

# --- Khóa list đặc biệt theo path (nếu YANG dùng key khác name/id) ----------
# Định dạng: {"đuôi_path": ["field1", "field2", ...]}. Khớp nếu path KẾT THÚC bằng key.
SPECIAL_KEYS: dict[str, list[str]] = {
    # ví dụ: "/access-operations": ["module-name", "path"],
}

# Thứ tự ưu tiên field làm khóa cho list-of-object khi không có rule đặc biệt.
DEFAULT_KEY_FIELDS = ("name", "id", "key", "index", "value")


def is_ignored_leaf(leaf_name: str) -> bool:
    return leaf_name.lower() in IGNORE_KEYS


def is_ignored_path(path: str) -> bool:
    return any(s in path for s in IGNORE_PATH_SUBSTR)


def is_timestamp(value) -> bool:
    return isinstance(value, str) and any(p.search(value) for p in IGNORE_VALUE_PATTERNS)
