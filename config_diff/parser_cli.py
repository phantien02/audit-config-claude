"""Parser CLI running-config Ericsson (text thụt lề) -> IR.

Hai pha:
  Pha A (_parse_children): dựng cây thô theo thụt lề, gom bản ghi lặp theo dấu '!'.
  Pha B (ir.lists_to_maps): list-of-object -> map keyed theo name/id/...  (dùng chung JSON).

Cú pháp (đã kiểm chứng trên gghk11/gghk17):
  key: value            -> leaf
  key [ a b c ]         -> leaf-list
  <từ đơn>              -> section/container (có con thụt sâu hơn)
  !                     -> kết thúc 1 bản ghi trong list lặp
"""

import re

_LEAFLIST_RE = re.compile(r"^([\w\-.]+)\s*\[\s*(.*?)\s*\]$")
_LEAF_RE = re.compile(r"^([\w\-.]+):(?:\s+(.*))?$")


def _tokenize(path: str):
    """Trả về list (indent, text), đã bỏ banner và dòng trống."""
    out = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for idx, raw in enumerate(f):
            line = raw.rstrip("\n").rstrip()
            stripped = line.strip()
            if not stripped:
                continue
            # bỏ dòng banner/prompt đầu file: "[host](...)# show running-config ..."
            if idx == 0 and ("]#" in line or "# show" in line or line.endswith("#")):
                continue
            indent = len(line) - len(line.lstrip(" "))
            out.append((indent, stripped))
    return out


def _parse_children(lines, pos, indent):
    """Parse các dòng có indent == `indent` (và con sâu hơn của chúng).

    Trả về (value, new_pos). value là dict (1 bản ghi) hoặc list[dict]
    (nhiều bản ghi ngăn bởi '!').
    """
    records = []          # các bản ghi đã chốt bởi '!'
    current: dict = {}    # bản ghi đang gom
    saw_separator = False

    while pos < len(lines):
        cur_indent, text = lines[pos]
        if cur_indent < indent:
            break                         # thuộc về cha
        if cur_indent > indent:
            # phòng thủ: dòng sâu bất thường không có section cha -> bỏ qua an toàn
            pos += 1
            continue

        if text == "!":                   # chốt bản ghi hiện tại
            saw_separator = True
            records.append(current)
            current = {}
            pos += 1
            continue

        m = _LEAFLIST_RE.match(text)
        if m:                             # leaf-list: key [ ... ]
            key, inner = m.group(1), m.group(2)
            _assign(current, key, sorted(inner.split()) if inner else [])
            pos += 1
            continue

        m = _LEAF_RE.match(text)
        if m:                             # leaf: key: value
            key, val = m.group(1), (m.group(2) or "")
            _assign(current, key, val)
            pos += 1
            continue

        # còn lại: section/container (từ đơn)
        key = text
        pos += 1
        if pos < len(lines) and lines[pos][0] > indent:
            child_val, pos = _parse_children(lines, pos, lines[pos][0])
            _assign(current, key, child_val)
        else:
            _assign(current, key, "<present>")   # bare word không có con -> flag

    if saw_separator:
        records.append(current)
        records = [r for r in records if r]       # bỏ bản ghi rỗng (trailing '!')
        return records, pos
    return current, pos


def _assign(container: dict, key: str, value):
    """Gán key vào container; nếu trùng key -> gom thành list (bản ghi lặp không có '!')."""
    if key not in container:
        container[key] = value
        return
    existing = container[key]
    if isinstance(existing, list) and existing and isinstance(existing[0], dict):
        existing.append(value)
    else:
        container[key] = [existing, value]


def parse_cli(path: str) -> dict:
    """Trả IR thô (giữ nguyên list-of-record, keyize làm sau)."""
    lines = _tokenize(path)
    if not lines:
        return {}
    root, _ = _parse_children(lines, 0, lines[0][0])
    return root
