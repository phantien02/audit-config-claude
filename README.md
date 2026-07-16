# audit-config-claude

Tool so sánh **ngữ nghĩa** (không theo dòng) file config node mạng lõi Ericsson, chỉ ra
chính xác điểm khác biệt (ADDED / REMOVED / CHANGED) và xuất báo cáo **Excel** + **HTML**.

Hỗ trợ:
- CLI running-config Ericsson thụt lề (`.txt`) — vEPC/SPGW
- NETCONF/YANG (`.json`) — AMF/MME…

## Nhanh
```bash
pip install openpyxl
python -m config_diff.main <fileA> <fileB> -o bao_cao
```
Xem hướng dẫn đầy đủ: [config_diff/README.md](config_diff/README.md)
Thiết kế chi tiết: [THIET_KE_TOOL_SO_SANH_CONFIG.md](THIET_KE_TOOL_SO_SANH_CONFIG.md)

## Vì sao chính xác hơn diff thường
So khớp theo **định danh đối tượng** (name/id hoặc bộ trường tự-dò chung cho cả 2 file),
không theo vị trí dòng → không báo nhầm "sửa" khi thực chất là thêm/xóa, bỏ nhiễu do đảo
thứ tự, và định vị chính xác trường thay đổi.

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

Bản `.exe` cũng chạy được ở **chế độ dòng lệnh** (không mở GUI) khi truyền tham số —
tiện chạy hàng loạt hoặc tự động hóa:
```
AuditConfig.exe <fileA> <fileB> -o <tên_báo_cáo>
```

> ⚠️ Repo chỉ chứa **mã nguồn**. File config thật và báo cáo sinh ra (`.txt`, `.json`,
> `.xlsx`, `.html`) chứa dữ liệu hạ tầng nhạy cảm nên bị loại trừ qua `.gitignore`.
