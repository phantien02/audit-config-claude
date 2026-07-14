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

> ⚠️ Repo chỉ chứa **mã nguồn**. File config thật và báo cáo sinh ra (`.txt`, `.json`,
> `.xlsx`, `.html`) chứa dữ liệu hạ tầng nhạy cảm nên bị loại trừ qua `.gitignore`.
