"""Hàm thuần cho GUI: kiểm tra đầu vào, suy đường dẫn, đếm kết quả.

KHÔNG import tkinter — để test được headless và tách bạch với lớp giao diện.
"""

import os

CLI_EXTS = (".txt", ".cfg", ".conf", ".cli")
JSON_EXTS = (".json",)


def classify_type(path: str) -> str:
    """Phân loại file theo đuôi mở rộng (khớp logic load() trong main.py)."""
    ext = os.path.splitext(path)[1].lower()
    if ext in JSON_EXTS:
        return "json"
    if ext in CLI_EXTS:
        return "cli"
    return "unknown"


def derive_out_prefix(path: str) -> str:
    """Bỏ đuôi .xlsx/.html nếu người dùng lỡ gõ, trả về tiền tố sạch."""
    low = path.lower()
    for ext in (".xlsx", ".html"):
        if low.endswith(ext):
            return path[: -len(ext)]
    return path


def validate_inputs(file_a: str, file_b: str, out_prefix: str):
    """Trả về chuỗi lỗi tiếng Việt nếu không hợp lệ, hoặc None nếu OK."""
    if not file_a or not file_b:
        return "Vui lòng chọn cả File A và File B."
    if not os.path.isfile(file_a):
        return f"Không tìm thấy File A:\n{file_a}"
    if not os.path.isfile(file_b):
        return f"Không tìm thấy File B:\n{file_b}"
    ta, tb = classify_type(file_a), classify_type(file_b)
    if ta == "unknown" or tb == "unknown":
        return "File phải có đuôi .txt (CLI) hoặc .json."
    if ta != tb:
        return "Chỉ so sánh 2 file cùng loại (txt↔txt hoặc json↔json)."
    if not out_prefix or not out_prefix.strip():
        return "Vui lòng chọn nơi lưu báo cáo."
    return None


def summarize_counts(changes) -> dict:
    """Đếm ADDED/REMOVED/CHANGED từ danh sách Change."""
    counts = {"ADDED": 0, "REMOVED": 0, "CHANGED": 0}
    for c in changes:
        if c.kind in counts:
            counts[c.kind] += 1
    return counts


def report_to_open(out_prefix: str, only) -> str:
    """Đường dẫn file nên mở sau khi chạy (ưu tiên HTML khi xuất cả hai)."""
    if only == "excel":
        return out_prefix + ".xlsx"
    return out_prefix + ".html"
