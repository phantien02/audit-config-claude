# Thiết kế tool so sánh config node mạng lõi (Ericsson EPC/AMF)

> Mục tiêu: so sánh **chính xác** 2 file config, chỉ ra ADDED / REMOVED / CHANGED theo
> ngữ nghĩa (không theo dòng), xuất báo cáo **Excel** và **HTML**.
> Phạm vi: 2 định dạng — CLI running-config Ericsson (`.txt`) và NETCONF/YANG (`.json`).

---

## 1. Nguyên tắc cốt lõi — vì sao KHÔNG diff theo dòng

Cả 2 định dạng đều là **danh sách các khối có khóa định danh**, và **thứ tự khối không mang ý nghĩa**.
Diff theo dòng (`diff`, `fc`, WinMerge…) ghép cặp theo vị trí → sai.

Ví dụ thật (gghk11 vs gghk17), diff báo "sửa 1 dòng":
```
< name: ms_ipv4_pool_ims_30_227
> name: ms_ipv4_pool_v_internet_7_155
```
Thực chất: pool `..._30_227` bị **XÓA**, pool `..._7_155` được **THÊM** — 2 đối tượng khác nhau.

**Giải pháp:** parse mỗi file thành **cây trung gian (IR)** → match theo **đường dẫn + khóa**, không theo dòng.

---

## 2. Kiến trúc

```
Parser TXT  ─┐
             ├─► IR (dict lồng nhau) ─► Normalize ─► Diff đệ quy ─► Report (Excel + HTML)
Parser JSON ─┘   list→map theo khóa     (lọc/sort)   (theo path)
```

Nguyên tắc: **2 parser riêng**, nhưng **normalize + diff + report DÙNG CHUNG**. Muốn thêm định
dạng mới (ví dụ config router khác) → chỉ viết thêm 1 parser trả về đúng IR.

Cấu trúc thư mục đề xuất:
```
config_diff/
  __init__.py
  ir.py            # định nghĩa IR + hàm tiện ích
  parser_json.py   # parse NETCONF/YANG JSON  -> IR
  parser_cli.py    # parse Ericsson CLI text  -> IR
  normalize.py     # lọc trường nhạy cảm, sort, mask
  differ.py        # so sánh đệ quy 2 IR -> danh sách Change
  report_excel.py  # xuất .xlsx (openpyxl)
  report_html.py   # xuất .html side-by-side
  config_rules.py  # rule: trường bỏ qua, khóa list đặc biệt
  main.py          # CLI: nhận 2 file, tự nhận diện định dạng, gọi pipeline
```

---

## 3. IR — Intermediate Representation

Quy về **dict Python lồng nhau** theo 3 loại node:

| Loại | Biểu diễn IR | Ví dụ |
|------|--------------|-------|
| Leaf (giá trị đơn) | `str` / `int` / `bool` | `"unblocked"` |
| Leaf-list (list scalar) | `list` đã **sort** | `["203.113.131.5", "203.113.131.6"]` |
| Container | `dict` {key → node} | `{"ip-prefix": "...", "status": "..."}` |
| List-of-object | `dict` **keyed theo định danh** | `{"[name=poolA]": {...}, "[name=poolB]": {...}}` |

> Mấu chốt của độ chính xác: **list-of-object → chuyển thành dict**, khóa là định danh của
> phần tử. Nhờ đó thứ tự không ảnh hưởng và ghép cặp theo đúng đối tượng.

### 3.1 Xác định khóa của list-of-object (đã kiểm chứng trên file thật)

Khảo sát HAAMF01.json: `name`=13 list, `id`=6 list, **112 list không có name/id**.
→ Heuristic chọn khóa theo thứ tự ưu tiên:

```
def list_key(item: dict, path: str) -> str:
    # 1) rule đặc biệt theo path (config_rules.py) — nếu YANG dùng key khác
    if path in SPECIAL_KEYS:            # vd {"…/rule": ["name"], "…/x": ["a","b"]}
        return compose(item, SPECIAL_KEYS[path])
    # 2) quy ước YANG phổ biến
    for k in ("name", "id", "key", "index"):
        if k in item:
            return f"[{k}={item[k]}]"
    # 3) khóa tổ hợp = toàn bộ trường scalar (ổn định, không phụ thuộc thứ tự)
    scalars = {k: v for k, v in item.items() if not isinstance(v, (dict, list))}
    if scalars:
        return "[" + ";".join(f"{k}={scalars[k]}" for k in sorted(scalars)) + "]"
    # 4) bất đắc dĩ: hash nội dung đã chuẩn hóa (2 phần tử giống hệt sẽ trùng khóa)
    return "[#" + stable_hash(item) + "]"
```

Nếu 2 phần tử sinh trùng khóa → gắn hậu tố `#0, #1` để không mất dữ liệu (và log cảnh báo).

---

## 4. Parser JSON (NETCONF/YANG) — `parser_json.py`

Dễ nhất vì JSON đã có cấu trúc.

```
import json

def parse_json(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    root = doc.get("data", doc)          # cả 2 file đều bọc trong "data"
    return _to_ir(root, "")

def _to_ir(node, path):
    if isinstance(node, dict):
        return {k: _to_ir(v, f"{path}/{k}") for k, v in node.items()}
    if isinstance(node, list):
        # leaf-list (list scalar) -> sort
        if not node or not isinstance(node[0], dict):
            return sorted(node, key=repr)
        # list-of-object -> map theo khóa
        out = {}
        for item in node:
            key = list_key(item, path)
            key = _dedup(out, key)       # gắn #n nếu trùng
            out[key] = _to_ir(item, f"{path}/{key}")
        return out
    return node                          # scalar
```

---

## 5. Parser CLI Ericsson (text thụt lề) — `parser_cli.py`  ⭐ phần khó

### 5.1 Cú pháp quan sát được
- Dòng 1: banner/prompt `[vEPC_GGHK11](SPGW Configuration)#  ...` → **bỏ** (khác theo hostname).
- Thụt lề (số space) = độ sâu lồng nhau.
- `key: value` → **leaf**.
- `key [ a b c ]` → **leaf-list** (tách theo space trong ngoặc).
- Từ đơn, không có `:` → **section/container** (vd `vspgw`, `dscp-profile-list`, `shared-ip-pool`).
- `!` → **dấu kết thúc 1 bản ghi** trong list lặp lại (các khối `name:` liên tiếp dưới cùng container).
- Khóa của bản ghi lặp: trường `name:` (giống YANG).

### 5.2 Thuật toán (indent-stack)

```
import re

def parse_cli(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        lines = f.readlines()[1:]        # bỏ dòng banner

    root = {}
    # stack các (indent, container_dict). container_dict là nơi ghi con hiện tại.
    stack = [(-1, root)]
    pending_record = None                # bản ghi đang gom cho tới khi gặp '!'

    for raw in lines:
        line = raw.rstrip("\n")
        if not line.strip():
            continue
        indent = len(line) - len(line.lstrip(" "))
        text = line.strip()

        if text == "!":                  # đóng bản ghi hiện tại
            pending_record = None
            # pop mọi thứ sâu hơn indent của '!'
            while stack and stack[-1][0] >= indent:
                stack.pop()
            continue

        # lùi stack về đúng cha theo indent
        while stack and stack[-1][0] >= indent:
            stack.pop()
        parent = stack[-1][1]

        m = re.match(r"^([\w\-.]+)\s*\[\s*(.*?)\s*\]$", text)      # leaf-list: key [ ... ]
        if m:
            key, inner = m.group(1), m.group(2)
            parent[key] = sorted(inner.split()) if inner else []
            continue

        if ": " in text or text.endswith(":"):                    # leaf: key: value
            key, _, val = text.partition(":")
            parent[key.strip()] = val.strip()
            continue

        # còn lại: section/container (từ đơn) -> tạo dict con
        section = text
        child = {}
        parent[section] = _merge_or_list(parent, section, child)  # xem 5.3
        stack.append((indent, child))

    return _lists_to_maps(root)          # xem 5.4
```

### 5.3 Gom bản ghi lặp lại
Dưới 1 container (vd `dscp-profile`) có nhiều bản ghi phân tách bởi `!`. Khi parser gặp lại
cùng section ở cùng indent, hoặc gặp các khối `name:` nối tiếp, cần gom vào **list tạm**:
- Cách đơn giản & vững: parser giai đoạn 1 tạo **list các bản ghi thô** cho mỗi container
  (mỗi lần gặp `!` chốt 1 phần tử).
- Giai đoạn 2 (`_lists_to_maps`) duyệt IR: **bất kỳ container nào chứa list các dict có `name`**
  → chuyển thành **map keyed theo `name`** bằng đúng `list_key()` ở mục 3.1 (DÙNG CHUNG với JSON).

> Khuyến nghị triển khai: viết parser CLI theo 2 pha cho rõ ràng —
> **Pha A** tokenize thành cây thô (giữ list); **Pha B** `_lists_to_maps` chuẩn hóa list→map.
> Pha B dùng lại logic của JSON để đảm bảo 2 định dạng ra IR đồng nhất.

### 5.4 Kiểm chứng parser (bắt buộc)
- Round-trip sanity: số leaf parse được ≈ số dòng `key: value` trong file (`grep -c ": "`).
- In ra vài path sâu và đối chiếu mắt thường với file gốc.
- Test riêng cho leaf-list (`trusted-dns [ ... ]`) và khối lặp (`dscp-profile`, `shared-ip-pool`).

---

## 6. Normalize + lọc trường nhạy cảm/biến động — `normalize.py` + `config_rules.py`

Theo lựa chọn: **BỎ QUA** khi so sánh các trường nhạy cảm/biến động để giảm nhiễu.

```
# config_rules.py
IGNORE_KEYS = {           # so khớp theo tên leaf (không phân biệt hoa/thường)
    "public-key", "private-key", "hidden-private-key",
    "certificate", "cert", "ca-certs", "passphrase", "secret", "password",
}
IGNORE_PATH_SUBSTR = [    # so khớp nếu path chứa chuỗi
    "ietf-keystore:keystore",
    "internal-certificatestore",
    "certm",
]
IGNORE_VALUE_PATTERNS = [ # trường có giá trị dạng timestamp
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}",   # ISO time
]
# Bản thân hostname trong banner đã bị bỏ ở parser. Nếu cần bỏ thêm trường
# 'version', 'node-name'… thì thêm vào IGNORE_KEYS ở đây.
```

```
# normalize.py
def normalize(ir, path=""):
    if isinstance(ir, dict):
        out = {}
        for k, v in ir.items():
            leaf = k.split("=")[0].strip("[]").lower()
            if leaf in IGNORE_KEYS:                         continue
            p = f"{path}/{k}"
            if any(s in p for s in IGNORE_PATH_SUBSTR):      continue
            out[k] = normalize(v, p)
        return out
    if isinstance(ir, list):
        return sorted((normalize(x, path) for x in ir), key=repr)
    if isinstance(ir, str) and any(re.search(p, ir) for p in IGNORE_VALUE_PATTERNS):
        return "<IGNORED_TIMESTAMP>"
    return ir
```

> Toàn bộ danh sách bỏ qua tập trung tại `config_rules.py` để dễ audit và điều chỉnh —
> **không hardcode rải rác**. Mỗi lần chạy nên in ra "đã bỏ qua N trường theo rule X".

---

## 7. Diff đệ quy — `differ.py`

```
class Change:
    # kind: "ADDED" | "REMOVED" | "CHANGED"
    def __init__(self, kind, path, old=None, new=None):
        self.kind, self.path, self.old, self.new = kind, path, old, new

def diff(a, b, path="") -> list:
    changes = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in a.keys() - b.keys():
            changes.append(Change("REMOVED", f"{path}/{k}", old=a[k]))
        for k in b.keys() - a.keys():
            changes.append(Change("ADDED",   f"{path}/{k}", new=b[k]))
        for k in a.keys() & b.keys():
            changes += diff(a[k], b[k], f"{path}/{k}")
    elif a != b:
        changes.append(Change("CHANGED", path, old=a, new=b))
    return changes
```

Gợi ý bổ sung:
- Với node bị ADDED/REMOVED là cả một cây con → có thể "flatten" thành nhiều dòng leaf để báo
  cáo chi tiết, hoặc gộp 1 dòng "cả khối [name=x] bị thêm/xóa" (tùy độ chi tiết mong muốn).
- Gắn thêm **module** (đoạn path đầu, vd `ericsson-pc-mm:mm`) vào mỗi Change để nhóm theo module.

---

## 8. Report

### 8.1 Excel — `report_excel.py` (openpyxl)
- 1 sheet **Summary**: đếm ADDED/REMOVED/CHANGED theo từng module.
- Mỗi module 1 sheet: cột `Kind | Path | Giá trị (File A) | Giá trị (File B)`.
- Tô màu: ADDED=xanh lá, REMOVED=đỏ, CHANGED=vàng. Freeze header, auto-filter, wrap text.
```
from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font
COLORS = {"ADDED":"C6EFCE","REMOVED":"FFC7CE","CHANGED":"FFEB9C"}
def write_excel(changes, out_path, file_a, file_b):
    wb = Workbook(); ...
    # nhóm changes theo module -> mỗi module 1 sheet; ghi dòng + fill màu theo kind
    wb.save(out_path)
```

### 8.2 HTML side-by-side — `report_html.py`
- Template 1 file .html tự chứa (inline CSS), 2 cột A|B, tô màu theo kind.
- Có ô lọc/tìm theo path + nút thu gọn theo module. Không cần thư viện ngoài.
```
def write_html(changes, out_path, file_a, file_b):
    rows = "".join(f"<tr class='{c.kind}'><td>{c.kind}</td><td>{esc(c.path)}</td>"
                   f"<td>{esc(c.old)}</td><td>{esc(c.new)}</td></tr>" for c in changes)
    html = TEMPLATE.format(a=file_a, b=file_b, rows=rows)   # TEMPLATE có <style> inline
    open(out_path,"w",encoding="utf-8").write(html)
```

---

## 9. `main.py` — pipeline + tự nhận diện định dạng

```
def load(path):
    return parse_json(path) if path.lower().endswith(".json") else parse_cli(path)

def run(file_a, file_b, out_prefix):
    a = normalize(load(file_a));  b = normalize(load(file_b))
    changes = diff(a, b)
    write_excel(changes, out_prefix + ".xlsx", file_a, file_b)
    write_html (changes, out_prefix + ".html", file_a, file_b)
    print(f"Tổng {len(changes)} khác biệt. Xem {out_prefix}.xlsx / .html")

# Dùng:  python -m config_diff.main gghk11.txt gghk17.txt bao_cao_gghk
#        python -m config_diff.main HAAMF01_...json HKAMF01_...json bao_cao_amf
```

Yêu cầu môi trường: Python 3.9+, `pip install openpyxl`. Chạy tốt trên Windows.

---

## 10. Thứ tự triển khai đề xuất
1. `ir.py` + `parser_json.py` + `differ.py` → chạy được cho cặp JSON trước (dễ, kiểm chứng nhanh).
2. `report_excel.py` → có output nhìn được.
3. `parser_cli.py` (2 pha) → dùng lại `list_key`/`_lists_to_maps` chung với JSON.
4. `normalize.py` + `config_rules.py` → bật lọc, tinh chỉnh danh sách bỏ qua.
5. `report_html.py`.
6. Viết unit test cho parser CLI (phần dễ sai nhất): leaf, leaf-list, khối `!` lặp, thụt lề nhiều cấp.

## 11. Rủi ro cần lưu ý
- **Parser CLI** là nơi dễ sai nhất → luôn kiểm chứng số leaf và spot-check path.
- **Chọn khóa list**: 112 list JSON không có name/id → phải có nhánh khóa tổ hợp/hash, nếu không
  sẽ ghép cặp sai. Test kỹ nhánh này.
- So sánh chỉ đúng khi **2 file cùng loại node** (gghk↔gghk, AMF↔AMF). Không so chéo txt↔json.
- Nếu về sau cần so nhiều node cùng lúc (audit hàng loạt) → giữ nguyên IR, chỉ bọc thêm vòng lặp
  và gộp báo cáo; kiến trúc đã sẵn sàng.
