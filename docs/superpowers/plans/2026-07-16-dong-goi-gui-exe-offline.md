# Đóng gói tool so sánh config thành bản GUI .exe cài offline — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bọc tool CLI `config_diff` bằng một GUI Tkinter tối giản và đóng gói thành một file `AuditConfig.exe` chạy offline trên mọi máy Windows.

**Architecture:** GUI là lớp vỏ mỏng. Logic thuần (kiểm tra đầu vào, suy đường dẫn, đếm kết quả) nằm ở `config_diff/gui_logic.py` (không import tkinter, có unit test). `config_diff/gui.py` chỉ dựng cửa sổ Tk và gọi `gui_logic` + `config_diff.main.run()`. `app.py` ở gốc repo là điểm vào cho PyInstaller. `packaging/build_exe.ps1` build ra `.exe`.

**Tech Stack:** Python 3.11, Tkinter (stdlib), openpyxl (đã có), `unittest` (stdlib — không thêm phụ thuộc test), PyInstaller (chỉ dùng lúc build).

## Global Constraints

- **Interpreter dùng để chạy/test trên máy dev:** `C:\Users\Admin\AppData\Local\Microsoft\WindowsApps\python.exe` (máy này KHÔNG có `py` launcher; `python`/`pip` trần trỏ lệch sang venv hermes). Mọi lệnh test dưới đây dùng đường dẫn đầy đủ này.
- **Không thêm phụ thuộc runtime mới** ngoài openpyxl. Test dùng `unittest` của stdlib.
- **`gui_logic.py` TUYỆT ĐỐI không import tkinter** (để test được headless và giữ ranh giới rõ ràng).
- **Chữ ký lõi (giữ nguyên, không sửa):** `config_diff.main.run(file_a, file_b, out_prefix, do_filter=True, only=None, verify=False)` trả về `list[Change]`; mỗi `Change` có thuộc tính `.kind ∈ {"ADDED","REMOVED","CHANGED"}`. Output ghi ra `out_prefix + ".xlsx"` và/hoặc `out_prefix + ".html"`.
- **Bản `--windowed` có `sys.stdout/stderr = None`** → phải redirect stdout/stderr khi gọi `run()` trong GUI, nếu không `print()` trong `run()` sẽ crash.
- Text hiển thị cho người dùng: tiếng Việt. Không văng traceback ra người dùng cuối.

## File Structure

- Create: `config_diff/gui_logic.py` — hàm thuần: `classify_type`, `derive_out_prefix`, `validate_inputs`, `summarize_counts`, `report_to_open`.
- Create: `config_diff/gui.py` — cửa sổ Tkinter, chạy `run()` trong luồng nền.
- Create: `app.py` — điểm vào PyInstaller (`from config_diff.gui import main`).
- Create: `tests/test_gui_logic.py` — unit test `unittest` cho `gui_logic`.
- Create: `packaging/build_exe.ps1` — build `.exe` (tự dò Python, hỗ trợ offline).
- Modify: `.gitignore` — thêm `build/`, `dist/`, `*.spec`, `packaging/vendor/`.
- Modify: `README.md` — thêm mục "Bản GUI" + "Đóng gói .exe".

---

### Task 1: `gui_logic.py` — hàm thuần + unit test

**Files:**
- Create: `config_diff/gui_logic.py`
- Test: `tests/test_gui_logic.py`

**Interfaces:**
- Consumes: không có (chỉ dùng `os` stdlib).
- Produces:
  - `classify_type(path: str) -> str` → `"json"` | `"cli"` | `"unknown"`
  - `derive_out_prefix(path: str) -> str`
  - `validate_inputs(file_a: str, file_b: str, out_prefix: str) -> str | None` (None = hợp lệ)
  - `summarize_counts(changes) -> dict` với khóa `"ADDED"/"REMOVED"/"CHANGED"`
  - `report_to_open(out_prefix: str, only) -> str`

- [ ] **Step 1: Viết test thất bại** — `tests/test_gui_logic.py`

```python
import os
import tempfile
import unittest
from types import SimpleNamespace

from config_diff import gui_logic as gl


class TestClassifyType(unittest.TestCase):
    def test_json(self):
        self.assertEqual(gl.classify_type("a.json"), "json")

    def test_cli_variants(self):
        for ext in ("a.txt", "a.cfg", "a.conf", "a.cli"):
            self.assertEqual(gl.classify_type(ext), "cli")

    def test_unknown(self):
        self.assertEqual(gl.classify_type("a.xml"), "unknown")

    def test_case_insensitive(self):
        self.assertEqual(gl.classify_type("A.JSON"), "json")


class TestDeriveOutPrefix(unittest.TestCase):
    def test_strips_xlsx(self):
        self.assertEqual(gl.derive_out_prefix("bao_cao.xlsx"), "bao_cao")

    def test_strips_html_case_insensitive(self):
        self.assertEqual(gl.derive_out_prefix("bao_cao.HTML"), "bao_cao")

    def test_keeps_plain(self):
        self.assertEqual(gl.derive_out_prefix("bao_cao"), "bao_cao")


class TestValidateInputs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.a = os.path.join(self.tmp, "a.txt")
        self.b = os.path.join(self.tmp, "b.txt")
        self.j = os.path.join(self.tmp, "c.json")
        for p in (self.a, self.b, self.j):
            with open(p, "w") as f:
                f.write("x")

    def test_ok(self):
        self.assertIsNone(gl.validate_inputs(self.a, self.b, "out"))

    def test_missing_selection(self):
        self.assertIsNotNone(gl.validate_inputs("", self.b, "out"))

    def test_missing_file(self):
        self.assertIsNotNone(gl.validate_inputs(self.a + "x", self.b, "out"))

    def test_mixed_types(self):
        msg = gl.validate_inputs(self.a, self.j, "out")
        self.assertIsNotNone(msg)
        self.assertIn("cùng loại", msg)

    def test_empty_out(self):
        self.assertIsNotNone(gl.validate_inputs(self.a, self.b, "   "))


class TestSummarizeCounts(unittest.TestCase):
    def test_counts(self):
        changes = [
            SimpleNamespace(kind="ADDED"),
            SimpleNamespace(kind="ADDED"),
            SimpleNamespace(kind="REMOVED"),
            SimpleNamespace(kind="CHANGED"),
        ]
        self.assertEqual(
            gl.summarize_counts(changes),
            {"ADDED": 2, "REMOVED": 1, "CHANGED": 1},
        )

    def test_empty(self):
        self.assertEqual(
            gl.summarize_counts([]),
            {"ADDED": 0, "REMOVED": 0, "CHANGED": 0},
        )


class TestReportToOpen(unittest.TestCase):
    def test_excel_only(self):
        self.assertEqual(gl.report_to_open("out", "excel"), "out.xlsx")

    def test_html_only(self):
        self.assertEqual(gl.report_to_open("out", "html"), "out.html")

    def test_both_prefers_html(self):
        self.assertEqual(gl.report_to_open("out", None), "out.html")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Chạy test cho chắc là fail**

Run:
```
"C:\Users\Admin\AppData\Local\Microsoft\WindowsApps\python.exe" -m unittest discover -s tests -v
```
Expected: FAIL — `ModuleNotFoundError: No module named 'config_diff.gui_logic'` (chưa tạo module).

- [ ] **Step 3: Viết `config_diff/gui_logic.py`**

```python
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
```

- [ ] **Step 4: Chạy test cho chắc là pass**

Run:
```
"C:\Users\Admin\AppData\Local\Microsoft\WindowsApps\python.exe" -m unittest discover -s tests -v
```
Expected: PASS — tất cả test OK (OK, ran N tests).

- [ ] **Step 5: Commit**

```
git add config_diff/gui_logic.py tests/test_gui_logic.py
git commit -m "feat: thêm gui_logic (hàm thuần cho GUI) + unit test"
```

---

### Task 2: `gui.py` + `app.py` — cửa sổ Tkinter và điểm vào

**Files:**
- Create: `config_diff/gui.py`
- Create: `app.py`

**Interfaces:**
- Consumes: `config_diff.gui_logic` (Task 1), `config_diff.main.run(...)` (lõi hiện có).
- Produces: `config_diff.gui.main()` — hàm khởi động GUI; `python -m config_diff.gui` chạy được.

- [ ] **Step 1: Viết `config_diff/gui.py`**

```python
"""GUI Tkinter tối giản cho tool so sánh config. Lớp vỏ mỏng gọi lại main.run()."""

import contextlib
import io
import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

from . import gui_logic
from . import main as core  # alias: tránh def main() bên dưới che khuất module main

_last_dir = {"value": ""}  # nhớ thư mục mở gần nhất


def _pick_file(entry_var):
    init = _last_dir["value"] or os.getcwd()
    path = filedialog.askopenfilename(
        title="Chọn file config",
        initialdir=init,
        filetypes=[("Config", "*.txt *.json"), ("Tất cả", "*.*")],
    )
    if path:
        entry_var.set(path)
        _last_dir["value"] = os.path.dirname(path)


def _pick_save(entry_var):
    init = _last_dir["value"] or os.getcwd()
    path = filedialog.asksaveasfilename(
        title="Lưu báo cáo (tên tiền tố)",
        initialdir=init,
        defaultextension="",
        filetypes=[("Tiền tố báo cáo", "*.*")],
    )
    if path:
        entry_var.set(gui_logic.derive_out_prefix(path))


def main():
    root = tk.Tk()
    root.title("So sánh config node mạng lõi (EPC/AMF)")
    root.geometry("640x300")
    root.resizable(True, False)

    va, vb, vout = tk.StringVar(), tk.StringVar(), tk.StringVar()
    v_only = tk.StringVar(value="both")   # both | excel | html
    v_filter = tk.BooleanVar(value=True)
    v_status = tk.StringVar(value="Sẵn sàng")

    pad = {"padx": 8, "pady": 4}
    frm = tk.Frame(root)
    frm.pack(fill="both", expand=True, padx=10, pady=10)

    def _row(r, label, var, cmd):
        tk.Label(frm, text=label, width=8, anchor="w").grid(row=r, column=0, **pad)
        tk.Entry(frm, textvariable=var).grid(row=r, column=1, sticky="ew", **pad)
        tk.Button(frm, text="Chọn...", command=cmd).grid(row=r, column=2, **pad)

    frm.columnconfigure(1, weight=1)
    _row(0, "File A:", va, lambda: _pick_file(va))
    _row(1, "File B:", vb, lambda: _pick_file(vb))
    _row(2, "Lưu vào:", vout, lambda: _pick_save(vout))

    opt = tk.Frame(frm)
    opt.grid(row=3, column=0, columnspan=3, sticky="w", **pad)
    tk.Label(opt, text="Xuất:").pack(side="left")
    for text, val in (("Cả Excel + HTML", "both"), ("Chỉ Excel", "excel"), ("Chỉ HTML", "html")):
        tk.Radiobutton(opt, text=text, variable=v_only, value=val).pack(side="left", padx=4)

    tk.Checkbutton(
        frm, text="Lọc key/cert/timestamp (khuyến nghị)", variable=v_filter
    ).grid(row=4, column=0, columnspan=3, sticky="w", **pad)

    btn = tk.Button(frm, text="So sánh", height=2)
    btn.grid(row=5, column=0, columnspan=3, sticky="ew", **pad)

    tk.Label(root, textvariable=v_status, anchor="w", relief="sunken").pack(
        fill="x", side="bottom"
    )

    def on_done(counts, prefix, only):
        btn.config(state="normal")
        v_status.set("Xong")
        total = sum(counts.values())
        msg = (
            f"Hoàn tất. Tổng {total} khác biệt —\n"
            f"ADDED={counts['ADDED']}, REMOVED={counts['REMOVED']}, "
            f"CHANGED={counts['CHANGED']}.\n\nMở báo cáo bây giờ?"
        )
        if messagebox.askyesno("Kết quả", msg):
            target = gui_logic.report_to_open(prefix, None if only == "both" else only)
            try:
                os.startfile(target)  # noqa: for Windows
            except OSError:
                os.startfile(os.path.dirname(os.path.abspath(prefix)) or ".")

    def on_error(exc):
        btn.config(state="normal")
        v_status.set("Lỗi")
        messagebox.showerror("Có lỗi khi so sánh", f"{exc}")

    def worker(a, b, prefix, only, do_filter):
        try:
            only_arg = None if only == "both" else only
            buf = io.StringIO()  # bản .exe --windowed có stdout=None -> hứng vào đây
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                changes = core.run(a, b, prefix, do_filter=do_filter, only=only_arg)
            counts = gui_logic.summarize_counts(changes)
            root.after(0, on_done, counts, prefix, only)
        except Exception as exc:  # noqa: BLE001 — gom mọi lỗi để báo thân thiện
            root.after(0, on_error, exc)

    def on_compare():
        a, b, prefix = va.get().strip(), vb.get().strip(), vout.get().strip()
        err = gui_logic.validate_inputs(a, b, prefix)
        if err:
            messagebox.showwarning("Thiếu thông tin", err)
            return
        btn.config(state="disabled")
        v_status.set("Đang xử lý…")
        threading.Thread(
            target=worker,
            args=(a, b, prefix, v_only.get(), v_filter.get()),
            daemon=True,
        ).start()

    btn.config(command=on_compare)
    root.mainloop()


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: Viết `app.py` (điểm vào PyInstaller)**

`app.py` ở gốc repo import package bằng đường dẫn tuyệt đối (tránh lỗi relative-import khi PyInstaller chạy script trực tiếp). Không tham số → mở GUI; có tham số → chạy chế độ CLI (dùng lại `config_diff.main`) để bản `.exe` cũng chạy headless được (tiện tự động hóa / kiểm thử end-to-end). Chế độ CLI cũng cần redirect stdout/stderr vì bản `--windowed` có `sys.stdout=None`:

```python
"""Điểm vào cho bản đóng gói .exe (PyInstaller).

- Không có tham số dòng lệnh -> mở GUI.
- Có tham số -> chạy chế độ CLI (dùng lại config_diff.main) để bản .exe cũng
  chạy được không cần giao diện (tiện tự động hóa / kiểm thử).
"""

import sys


def main():
    if len(sys.argv) > 1:
        import contextlib
        import io

        from config_diff.main import main as cli_main

        # Bản --windowed có sys.stdout/stderr = None -> hứng vào buffer để các
        # lệnh print() trong pipeline không gây lỗi khi chạy chế độ CLI.
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            cli_main()
    else:
        from config_diff.gui import main as gui_main

        gui_main()


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Xác minh GUI chạy từ source (kiểm thử thủ công)**

Run:
```
"C:\Users\Admin\AppData\Local\Microsoft\WindowsApps\python.exe" app.py
```
Kiểm tra thủ công:
1. Cửa sổ mở, không văng lỗi console.
2. Chọn `gghk11.txt` (A), `gghk17.txt` (B), đặt "Lưu vào" = `demo_gui_gghk`.
3. Bấm **So sánh** → cửa sổ không đơ, status đổi "Đang xử lý…".
4. Hộp kết quả hiện: `Tổng 291 khác biệt — ADDED=124, REMOVED=117, CHANGED=50` (đối chiếu số CLI đã chạy trước đó).
5. Bấm "Có" → mở `demo_gui_gghk.html` bằng trình duyệt mặc định.
6. Sinh ra `demo_gui_gghk.xlsx` và `demo_gui_gghk.html` trong thư mục.

- [ ] **Step 4: Xác minh chặn file khác loại**

Chạy lại GUI, chọn A = `gghk11.txt`, B = `HAAMF01_20260612170717.json`, bấm So sánh.
Expected: hộp cảnh báo "Chỉ so sánh 2 file cùng loại (txt↔txt hoặc json↔json)." — KHÔNG chạy, KHÔNG văng traceback.

- [ ] **Step 5: Dọn file demo tạm và commit**

```
rm -f demo_gui_gghk.xlsx demo_gui_gghk.html
git add config_diff/gui.py app.py
git commit -m "feat: thêm GUI Tkinter + điểm vào app.py cho bản đóng gói"
```

---

### Task 3: `build_exe.ps1` + `.gitignore` — đóng gói .exe offline

**Files:**
- Create: `packaging/build_exe.ps1`
- Modify: `.gitignore`

**Interfaces:**
- Consumes: `app.py` (Task 2), `config_diff/*`.
- Produces: `dist/AuditConfig.exe`.

- [ ] **Step 1: Cập nhật `.gitignore`**

Thêm khối sau vào cuối `.gitignore`:

```gitignore
# === Đóng gói PyInstaller (không commit binary/wheel) ===
build/
dist/
*.spec
packaging/vendor/
```

- [ ] **Step 2: Viết `packaging/build_exe.ps1`**

```powershell
# Build AuditConfig.exe (GUI) bằng PyInstaller.
# Dùng: chạy từ đâu cũng được, script tự chuyển về thư mục gốc repo.
#   powershell -ExecutionPolicy Bypass -File packaging\build_exe.ps1
$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

# 1) Dò Python hợp lệ (né PATH lệch: python/pip trần có thể trỏ sai).
function Find-Python {
    $py = Get-Command py -ErrorAction SilentlyContinue
    if ($py) {
        & py -3 -c "import sys" 2>$null
        if ($LASTEXITCODE -eq 0) { return @{ Exe = "py"; Pre = @("-3") } }
    }
    $wa = Join-Path $env:LOCALAPPDATA "Microsoft\WindowsApps\python.exe"
    if (Test-Path $wa) { return @{ Exe = $wa; Pre = @() } }
    $p = Get-Command python -ErrorAction SilentlyContinue
    if ($p) { return @{ Exe = $p.Source; Pre = @() } }
    throw "Khong tim thay Python 3. Cai Python 3 roi chay lai."
}
$PY = Find-Python
Write-Host "Dung Python: $($PY.Exe) $($PY.Pre -join ' ')"

# 2) Cai phu thuoc build: offline neu co packaging\vendor, khong thi online.
# Luu y: $ErrorActionPreference="Stop" KHONG bat loi tu native exe (pip/PyInstaller)
# theo ma thoat != 0, nen phai kiem tra $LASTEXITCODE thu cong sau moi lenh.
$vendor = Join-Path $PSScriptRoot "vendor"
if (Test-Path $vendor) {
    Write-Host "Cai OFFLINE tu $vendor"
    & $PY.Exe @($PY.Pre) -m pip install --no-index --find-links $vendor pyinstaller openpyxl
} else {
    Write-Host "Cai ONLINE pyinstaller + openpyxl"
    & $PY.Exe @($PY.Pre) -m pip install pyinstaller openpyxl
}
if ($LASTEXITCODE -ne 0) { throw "pip install that bai (ma thoat $LASTEXITCODE). Kiem tra mang hoac packaging\vendor." }

# 3) Build .exe (mot file, khong console den).
& $PY.Exe @($PY.Pre) -m PyInstaller --onefile --windowed --name AuditConfig `
    --hidden-import openpyxl --collect-submodules openpyxl `
    app.py
if ($LASTEXITCODE -ne 0) { throw "PyInstaller that bai (ma thoat $LASTEXITCODE)." }

$exe = Join-Path $root "dist\AuditConfig.exe"
if (Test-Path $exe) {
    Write-Host "XONG. File: $exe"
} else {
    throw "Build khong tao ra $exe"
}
```

Ghi chú tạo `vendor/` để build offline (làm 1 lần trên máy có mạng):
```
"C:\Users\Admin\AppData\Local\Microsoft\WindowsApps\python.exe" -m pip download pyinstaller openpyxl -d packaging\vendor
```

- [ ] **Step 3: Chạy build**

Run:
```
powershell -ExecutionPolicy Bypass -File packaging\build_exe.ps1
```
Expected: in "XONG. File: ...\dist\AuditConfig.exe" và file tồn tại. (Lần đầu cần mạng để cài PyInstaller; build mất 1–3 phút.)

- [ ] **Step 4: Xác minh .exe thật sự chạy (kiểm thử thủ công)**

Nhấp đúp `dist\AuditConfig.exe` (hoặc chạy từ terminal). Lặp lại kịch bản Task 2 Step 3 với `gghk11.txt`/`gghk17.txt`, đặt "Lưu vào" = `demo_exe_gghk`.
Expected: GUI mở (không cửa sổ console đen), So sánh ra `Tổng 291 khác biệt`, mở được báo cáo, sinh `demo_exe_gghk.xlsx` + `.html`.

- [ ] **Step 5: Dọn file demo tạm và commit**

```
rm -f demo_exe_gghk.xlsx demo_exe_gghk.html
git add .gitignore packaging/build_exe.ps1
git commit -m "build: script đóng gói AuditConfig.exe (PyInstaller, hỗ trợ offline)"
```

---

### Task 4: README — hướng dẫn bản GUI và đóng gói

**Files:**
- Modify: `README.md`

**Interfaces:**
- Consumes: hành vi của `gui.py` (Task 2) và `build_exe.ps1` (Task 3).
- Produces: tài liệu người dùng.

- [ ] **Step 1: Thêm 2 mục vào `README.md`**

Chèn khối sau vào `README.md`, ngay trước dòng cảnh báo `> ⚠️ Repo chỉ chứa **mã nguồn**...`:

```markdown
## Bản GUI (không cần dòng lệnh)

Chạy từ mã nguồn:
```bash
python -m config_diff.gui
```
Cửa sổ hiện ra: chọn **File A**, **File B**, nơi **Lưu vào** (tên tiền tố báo cáo),
chọn định dạng xuất và bấm **So sánh**. Xong sẽ hỏi mở báo cáo ngay.

## Đóng gói thành file .exe (cài offline)

Sản phẩm giao cho người dùng cuối là **một file `AuditConfig.exe`** — đã nhúng sẵn
Python + openpyxl, copy sang máy Windows nào cũng chạy, **không cần cài đặt, không cần
internet**.

Build trên máy dev (có Python):
```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_exe.ps1
```
Kết quả: `dist\AuditConfig.exe`. Script tự dò đúng Python và tự cài PyInstaller.

**Build offline** (máy dev không có mạng): tải sẵn wheel một lần trên máy có mạng rồi copy
`packaging\vendor\` sang; script sẽ tự cài offline từ đó:
```powershell
python -m pip download pyinstaller openpyxl -d packaging\vendor
```
```

- [ ] **Step 2: Xác minh README render đúng**

Mở `README.md` đọc lại: 2 mục mới hiển thị đúng, code block đóng mở khớp, không lỗi markdown lồng nhau.

- [ ] **Step 3: Commit**

```
git add README.md
git commit -m "docs: hướng dẫn bản GUI và đóng gói AuditConfig.exe"
```

---

## Self-Review

**Spec coverage:**
- GUI Tkinter tối giản + checkbox → Task 2 (radio Xuất, checkbox Lọc, ô Lưu vào). ✔
- Tái dùng lõi, GUI là vỏ mỏng → Task 1 (logic thuần) + Task 2 (vỏ Tk gọi run()). ✔
- Chạy nền không đơ, báo lỗi tiếng Việt, tự mở báo cáo → Task 2. ✔
- Chặn file khác loại → Task 1 (`validate_inputs`) + Task 2 Step 4. ✔
- Standalone .exe onefile/windowed, hidden-import openpyxl → Task 3. ✔
- Tự dò Python (né PATH lệch) → Task 3 `Find-Python`. ✔
- Build offline từ vendor/ → Task 3 + README Task 4. ✔
- Xử lý stdout=None của bản windowed → Task 2 `worker` redirect. ✔
- .gitignore build/dist/spec/vendor → Task 3. ✔
- Kiểm thử: chạy GUI source, build exe, chạy exe, test lỗi khác loại → Task 2/3. ✔
- Không đưa `--verify` lên GUI → tuân thủ (GUI không có). ✔

**Điều chỉnh so với spec:** spec ghi PyInstaller trỏ `config_diff/gui.py`; plan dùng `app.py` ở gốc làm điểm vào để tránh lỗi relative-import khi PyInstaller chạy script trực tiếp — cùng ý đồ, an toàn hơn.

**Placeholder scan:** không có TBD/TODO; mọi step code đều có mã đầy đủ. ✔

**Type consistency:** `validate_inputs/derive_out_prefix/summarize_counts/report_to_open/classify_type` dùng đồng nhất tên và chữ ký giữa Task 1 (định nghĩa + test) và Task 2 (gọi). `report_to_open(prefix, None|"excel"|"html")` — Task 2 truyền `None if only=="both" else only`, khớp. `main.run(..., do_filter=, only=)` khớp chữ ký lõi. ✔
