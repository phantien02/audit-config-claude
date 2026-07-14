"""Xuất báo cáo Excel (.xlsx) bằng openpyxl.

- Sheet Summary: đếm ADDED/REMOVED/CHANGED theo module.
- Mỗi module 1 sheet: Kind | Path | Giá trị (A) | Giá trị (B), tô màu theo kind.
"""

import re

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import differ

_FILL = {
    "ADDED": PatternFill("solid", fgColor="C6EFCE"),
    "REMOVED": PatternFill("solid", fgColor="FFC7CE"),
    "CHANGED": PatternFill("solid", fgColor="FFEB9C"),
}
_HEADER_FILL = PatternFill("solid", fgColor="305496")
_HEADER_FONT = Font(color="FFFFFF", bold=True)
_WRAP = Alignment(vertical="top", wrap_text=True)


def _safe_sheet_name(name, used):
    s = re.sub(r"[\\/*?:\[\]]", "_", name)[:28] or "module"
    base, n = s, 1
    while s in used:
        suffix = f"~{n}"
        s = base[: 31 - len(suffix)] + suffix
        n += 1
    used.add(s)
    return s


def _style_header(ws, headers):
    ws.append(headers)
    for col, _ in enumerate(headers, 1):
        c = ws.cell(row=1, column=col)
        c.fill = _HEADER_FILL
        c.font = _HEADER_FONT
        c.alignment = _WRAP
    ws.freeze_panes = "A2"


def write_excel(changes, out_path, file_a, file_b):
    wb = Workbook()
    summary = differ.summarize(changes)

    # --- Sheet Summary ---
    ws = wb.active
    ws.title = "Summary"
    ws["A1"] = "File A"; ws["B1"] = file_a
    ws["A2"] = "File B"; ws["B2"] = file_b
    ws["A3"] = "Tổng khác biệt"; ws["B3"] = len(changes)
    for c in ("A1", "A2", "A3"):
        ws[c].font = Font(bold=True)
    ws.append([])
    _row = 5
    ws.cell(row=_row, column=1, value="Module")
    for i, h in enumerate(["Module", "ADDED", "REMOVED", "CHANGED", "TỔNG"], 1):
        cell = ws.cell(row=_row, column=i, value=h)
        cell.fill = _HEADER_FILL; cell.font = _HEADER_FONT
    for module in sorted(summary):
        s = summary[module]
        total = s["ADDED"] + s["REMOVED"] + s["CHANGED"]
        ws.append([module, s["ADDED"], s["REMOVED"], s["CHANGED"], total])
    ws.column_dimensions["A"].width = 40
    for col in "BCDE":
        ws.column_dimensions[col].width = 12
    ws.column_dimensions["B"].width = 60  # cột value của 3 dòng đầu

    # --- Mỗi module 1 sheet ---
    used = {"Summary"}
    headers = ["Kind", "Path", f"Giá trị (A: {_short(file_a)})", f"Giá trị (B: {_short(file_b)})"]
    by_module = {}
    for c in changes:
        by_module.setdefault(c.module, []).append(c)

    for module in sorted(by_module):
        ws = wb.create_sheet(_safe_sheet_name(module, used))
        _style_header(ws, headers)
        for c in sorted(by_module[module], key=lambda x: (x.kind, x.path)):
            row = [c.kind, c.path, differ._fmt(c.old), differ._fmt(c.new)]
            ws.append(row)
            fill = _FILL.get(c.kind)
            r = ws.max_row
            for col in range(1, 5):
                cell = ws.cell(row=r, column=col)
                cell.alignment = _WRAP
                if fill:
                    cell.fill = fill
        widths = [12, 70, 45, 45]
        for i, w in enumerate(widths, 1):
            ws.column_dimensions[get_column_letter(i)].width = w
        ws.auto_filter.ref = f"A1:D{ws.max_row}"

    wb.save(out_path)
    return out_path


def _short(path, n=40):
    return path if len(path) <= n else "…" + path[-n:]
