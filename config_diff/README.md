# config_diff — Tool so sánh config node mạng lõi Ericsson

So sánh **ngữ nghĩa** (không theo dòng) 2 file config, chỉ ra chính xác điểm khác biệt
(ADDED / REMOVED / CHANGED) và xuất báo cáo **Excel** + **HTML**.

Hỗ trợ 2 định dạng:
- CLI running-config Ericsson thụt lề (`.txt`) — vEPC/SPGW
- NETCONF/YANG (`.json`) — AMF/MME…

## Vì sao chính xác hơn diff thường
- Parse mỗi file thành cây; **list-of-object được keyed theo định danh** (name/id hoặc bộ
  trường tự-dò), so khớp theo *đúng đối tượng* thay vì theo vị trí dòng → không báo nhầm
  "sửa" khi thực chất là thêm/xóa, và bỏ được nhiễu do đảo thứ tự.
- **Dò khóa chung cho cả 2 file** (`keyize.py`): với list không có name/id, chọn bộ trường
  đầu tối thiểu sao cho khóa duy nhất trong mỗi file → entry cùng định danh khớp nhau,
  khác biệt hiện ra là CHANGED chính xác.
- Bỏ qua trường nhạy cảm/biến động (key, cert, keystore, timestamp) — cấu hình ở
  `config_rules.py`.

## Cài đặt
```
pip install openpyxl        # phụ thuộc duy nhất
```

## Cách dùng
Chạy từ thư mục CHA của `config_diff` (ví dụ `D:\D-tienpc1\Audit config`):
```
python -m config_diff.main <fileA> <fileB> -o <tiền_tố_output> [tuỳ chọn]
```

Ví dụ:
```
python -m config_diff.main gghk11.txt gghk17.txt -o bao_cao_gghk
python -m config_diff.main HAAMF01_....json HKAMF01_....json -o bao_cao_amf
```

Tuỳ chọn:
| Cờ | Ý nghĩa |
|----|---------|
| `-o, --out` | tiền tố file output (mặc định `bao_cao_so_sanh`) |
| `--no-filter` | KHÔNG lọc key/cert/timestamp (so sánh tuyệt đối) |
| `--only excel` / `--only html` | chỉ xuất 1 định dạng |
| `--verify` | in số leaf + mẫu khóa tự-dò để kiểm chứng |

Kết quả: `<tiền_tố>.xlsx` (mỗi module 1 sheet, tô màu) và `<tiền_tố>.html`
(side-by-side, lọc/tìm theo path, bật/tắt ADDED/REMOVED/CHANGED).

> Mở HTML: nhấp đúp file, hoặc `python -m http.server` rồi mở qua localhost.

## Tinh chỉnh (config_rules.py)
- `IGNORE_KEYS`, `IGNORE_PATH_SUBSTR`, `IGNORE_VALUE_PATTERNS`: trường bỏ qua khi so.
- `SPECIAL_KEYS`: ép khóa cho 1 list cụ thể theo đuôi path (nếu tự-dò chưa đúng), ví dụ:
  `{"/ericsson-pc-mm:mm/imsins": ["imsi-number-series"]}`.
- `DEFAULT_KEY_FIELDS`: thứ tự ưu tiên field làm khóa đơn.

## Cấu trúc mã
```
config_diff/
  parser_json.py   JSON  -> IR thô
  parser_cli.py    CLI text -> IR thô (indent-stack + dấu '!')
  keyize.py        list-of-object -> map keyed, DÒ KHÓA CHUNG A↔B
  normalize.py     lọc key/cert/timestamp, sort leaf-list
  differ.py        so đệ quy -> Change; gom module theo tiền tố chung
  report_excel.py  xuất .xlsx (openpyxl)
  report_html.py   xuất .html side-by-side tự chứa
  config_rules.py  mọi rule lọc/khóa tập trung tại đây
  main.py          CLI pipeline
```

## Lưu ý
- Chỉ so 2 file **cùng loại node** (gghk↔gghk, AMF↔AMF). Không so chéo txt↔json.
- REMOVED/ADDED cao có thể là **khác biệt thật** giữa 2 node (ví dụ AMF có số IMSI series
  hay pool IP khác nhau) — kiểm tra `--verify` và sheet Summary để hiểu quy mô.
- Nếu 1 list tự-dò khóa chưa chuẩn (thấy add/remove bất thường), khai báo `SPECIAL_KEYS`.
