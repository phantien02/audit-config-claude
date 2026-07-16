# Thiết kế: Đóng gói tool so sánh config thành bản GUI .exe cài offline

Ngày: 2026-07-16

## Mục tiêu

Biến tool CLI `config_diff` hiện có thành một công cụ dễ dùng cho người không quen
dòng lệnh: một cửa sổ giao diện (GUI) để chọn 2 file config và xuất báo cáo, đóng gói
thành **một file `.exe` chạy offline** trên mọi máy Windows (kể cả máy không cài Python).

## Quyết định đã chốt (từ brainstorming)

1. **Hình thức:** GUI chọn file (không phải CLI hay drag-drop thuần).
2. **Máy đích:** phải chạy được cả máy có lẫn không có Python → đóng gói `.exe` standalone.
3. **Phạm vi GUI:** tối giản + vài checkbox (radio chọn định dạng xuất, checkbox lọc,
   ô tên/thư mục báo cáo). KHÔNG đưa `--verify` lên GUI.
4. **Framework GUI:** Tkinter (thư viện chuẩn, không thêm phụ thuộc, .exe nhẹ, ổn định).
5. **Đóng gói:** PyInstaller `--onefile --windowed`.

## Kiến trúc

GUI là **lớp vỏ mỏng** tái dùng toàn bộ pipeline lõi. Logic so sánh giữ một nguồn duy
nhất; GUI và CLI dùng chung `config_diff.main.run(...)`.

```
config_diff/
  parser_json.py, parser_cli.py, keyize.py, normalize.py,
  differ.py, report_excel.py, report_html.py, config_rules.py, main.py   (GIỮ NGUYÊN)
  gui.py            ← MỚI: cửa sổ Tkinter, gọi lại main.run()
packaging/
  build_exe.ps1     ← MỚI: build .exe bằng PyInstaller (hỗ trợ build offline)
  vendor/           ← (tùy chọn, KHÔNG commit) wheel tải sẵn để build offline
README.md           ← bổ sung mục "Cách dùng bản GUI" + "Đóng gói .exe"
.gitignore          ← bổ sung build/, dist/, *.spec, packaging/vendor/
```

**Nguyên tắc cô lập:** `gui.py` không chứa logic so sánh; nó chỉ thu thập lựa chọn của
người dùng, kiểm tra đầu vào, gọi `run()`, và hiển thị kết quả/lỗi. Sửa lõi không ảnh
hưởng GUI và ngược lại.

## Thành phần: `config_diff/gui.py`

### Bố cục cửa sổ (một cửa sổ duy nhất, xếp dọc)

- Tiêu đề: "So sánh config node mạng lõi (EPC/AMF)".
- **File A:** ô text (chỉ đọc) + nút `Chọn...` → filedialog, lọc `*.txt;*.json;*.*`.
- **File B:** tương tự.
- **Lưu vào:** ô text (thư mục + tên tiền tố báo cáo) + nút `Chọn...` → asksaveasfilename.
- **Xuất:** nhóm radio — `Cả Excel + HTML` (mặc định) / `Chỉ Excel` / `Chỉ HTML`.
- **[✓] Lọc key/cert/timestamp (khuyến nghị)** — checkbox, mặc định bật.
- Nút **So sánh**.
- Dòng **Trạng thái** ở đáy: mặc định "Sẵn sàng".

### Ánh xạ lựa chọn GUI → tham số `run()`

| GUI | Tham số `run()` |
|-----|-----------------|
| File A / File B | `file_a`, `file_b` |
| Lưu vào | `out_prefix` (bỏ đuôi `.xlsx/.html` nếu người dùng lỡ gõ) |
| Radio Xuất | `only=None` (cả hai) / `"excel"` / `"html"` |
| Checkbox Lọc | `do_filter=True/False` |
| (không có trên GUI) | `verify=False` |

### Hành vi

- Nút `Chọn...` của A/B nhớ thư mục vừa mở (biến module-level) để chọn file kế tiếp nhanh.
- Bấm **So sánh**:
  1. Kiểm tra đầu vào (xem mục Xử lý lỗi). Sai → messagebox, dừng.
  2. Vô hiệu hóa nút, status = "Đang xử lý…".
  3. Chạy `run()` trong **luồng nền** (`threading.Thread`) để cửa sổ không đơ.
  4. Kết quả trả về từ luồng nền được đẩy về luồng GUI qua `root.after(...)`
     (Tkinter không an toàn khi gọi từ thread khác).
- Xong thành công → messagebox tóm tắt:
  `Tổng N khác biệt — ADDED=a, REMOVED=r, CHANGED=c` + nút `Mở báo cáo`
  (mở file HTML nếu có, không thì Excel, bằng `os.startfile`) và `Mở thư mục`
  (`os.startfile(thư_mục)`). Bật lại nút So sánh, status = "Xong".

Ghi chú: `main.run()` hiện trả về `changes` (list). GUI tự đếm ADDED/REMOVED/CHANGED
từ `changes` để hiển thị tóm tắt — không cần sửa `run()`. Nếu cần, có thể bổ sung
thay đổi tối thiểu để `run()` trả thêm đường dẫn output; ưu tiên GUI tự suy ra đường
dẫn từ `out_prefix` + `only` để tránh sửa lõi.

### Xử lý lỗi (messagebox tiếng Việt, không văng traceback)

- Chưa chọn File A hoặc File B.
- File A/B không tồn tại / không đọc được.
- Hai file khác loại (`.txt`/CLI vs `.json`) — chặn theo đuôi mở rộng, báo:
  "Chỉ so sánh 2 file cùng loại (txt↔txt hoặc json↔json)."
- Chưa nhập nơi lưu.
- Bất kỳ exception nào khi chạy `run()` → bắt, hiện messagebox
  "Có lỗi khi so sánh: <tóm tắt>", status = "Lỗi", bật lại nút.

### Điểm vào

`gui.py` có `def main()` dựng `Tk()` và `if __name__ == "__main__": main()`.
Đây là script mục tiêu cho PyInstaller.

## Thành phần: `packaging/build_exe.ps1`

Chạy trên máy dev, cho ra `dist/AuditConfig.exe`.

### Dò Python đúng (quan trọng cho máy dev hiện tại)

Trên máy dev, `python`/`pip` trần đang trỏ lệch (venv hermes vs Python WindowsApps).
Script phải tự chọn interpreter hợp lệ theo thứ tự:
1. `py -3` (Python launcher) nếu có.
2. Python WindowsApps (`...\WindowsApps\python`) nếu có openpyxl/pip.
3. Báo lỗi rõ ràng nếu không tìm được Python phù hợp.

Mọi lệnh pip/pyinstaller gọi qua `& $py -m pip ...` / `& $py -m PyInstaller ...`
để bám đúng interpreter đã dò.

### Cài phụ thuộc build (online hoặc offline)

- Nếu `packaging/vendor/` tồn tại và có wheel → cài offline:
  `& $py -m pip install --no-index --find-links packaging/vendor pyinstaller openpyxl`
- Ngược lại → cài online: `& $py -m pip install pyinstaller openpyxl`

Cách tạo vendor (làm 1 lần trên máy có mạng, ghi trong README):
`py -3 -m pip download pyinstaller openpyxl -d packaging/vendor`

### Lệnh build

```powershell
& $py -m PyInstaller --onefile --windowed --name AuditConfig `
  --hidden-import openpyxl --collect-submodules openpyxl `
  config_diff/gui.py
```

Sau build: script in đường dẫn `dist/AuditConfig.exe` và nhắc chạy thử.

## Cài đặt / phân phối cho người dùng cuối (hướng offline)

- **Sản phẩm giao:** `dist/AuditConfig.exe` — đã nhúng Python + openpyxl. Copy vào máy
  Windows bất kỳ là chạy, **không cần cài đặt, không cần internet**. Đây là bản
  "cài offline" thực chất (thực ra là "copy & run", không cần cài).
- Người dùng nhấp đúp `.exe` → GUI mở → chọn file → So sánh → xem báo cáo.

## .gitignore

Bổ sung: `build/`, `dist/`, `*.spec`, `packaging/vendor/`. Repo chỉ giữ mã nguồn +
script build, đúng tinh thần README hiện tại (không commit binary/dữ liệu nhạy cảm).

## Kiểm thử / xác minh (bắt buộc trước khi báo hoàn thành)

1. **Chạy GUI từ source:** `py -3 config_diff/gui.py` (hoặc interpreter đã dò) — mở
   được cửa sổ, chọn `gghk11.txt`/`gghk17.txt`, bấm So sánh, ra báo cáo, tóm tắt đúng
   số liệu (đối chiếu với chạy CLI: ADDED=124, REMOVED=117, CHANGED=50).
2. **Build .exe:** chạy `packaging/build_exe.ps1`, xác nhận `dist/AuditConfig.exe` sinh ra.
3. **Chạy .exe:** mở `AuditConfig.exe`, lặp lại kịch bản (1) — xác nhận .exe thật sự
   sinh báo cáo (không chỉ build xong là xong).
4. **Kiểm thử lỗi:** thử chọn 1 file `.txt` + 1 file `.json` → phải hiện cảnh báo khác
   loại, không văng traceback.

## Phạm vi loại trừ (YAGNI)

- Không làm bản CLI mới (đã có `main.py`).
- Không đưa `--verify` lên GUI.
- Không thêm khung log chi tiết [1/5]…[5/5] trên GUI (người dùng chọn mức "tối giản +
  checkbox", không phải "đầy đủ + log").
- Không hỗ trợ so nhiều hơn 2 file cùng lúc.
- Không làm installer MSI/setup wizard — bản .exe copy-là-chạy đã đủ.
