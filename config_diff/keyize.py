"""Chuyển list-of-object -> map keyed, DÒ KEY CHUNG cho cả 2 file (A và B).

Vì sao cần liên-file: nhiều list YANG không có `name`/`id` (đo được 112 list ở AMF).
Nếu key mỗi file độc lập bằng toàn bộ trường, chỉ cần 1 field khác là entry thành
REMOVE+ADD giả. Ở đây ta chọn CÙNG một bộ trường-khóa cho cả A và B — bộ tối thiểu
các trường ĐẦU (quy ước YANG: leaf khóa đứng trước) sao cho khóa là duy nhất TRONG
mỗi file — nhờ đó entry "cùng định danh" khớp nhau và khác biệt hiện ra là CHANGED.
"""

from . import config_rules
from .ir import dedup_key, stable_hash

_MISSING = object()
_chosen_keys: dict[str, list] = {}   # path -> [field,...]  (log để review/override)


def reset_log():
    _chosen_keys.clear()


def key_log():
    return dict(_chosen_keys)


def _is_obj_list(x):
    return isinstance(x, list) and len(x) > 0 and all(isinstance(i, dict) for i in x)


def _scalar_fields(item: dict):
    return [k for k, v in item.items() if not isinstance(v, (dict, list))]


def _uniq_within(items, fields):
    if not items:
        return True
    ks = [tuple(str(it.get(f)) for f in fields) for it in items]
    return len(set(ks)) == len(items)


def detect_key_fields(a_items, b_items, path):
    """Chọn bộ trường-khóa dùng chung cho A và B."""
    # 1) rule đặc biệt theo đuôi path
    for suffix, fields in config_rules.SPECIAL_KEYS.items():
        if path.endswith(suffix):
            return list(fields)

    sample = (a_items or b_items)[0]
    scal = _scalar_fields(sample)

    def ok(fields):
        return _uniq_within(a_items, fields) and _uniq_within(b_items, fields)

    # 2) field quy ước đơn (name/id/...) nếu duy nhất trong CẢ hai file
    for k in config_rules.DEFAULT_KEY_FIELDS:
        if k in scal and ok([k]):
            return [k]

    # 3) prefix tối thiểu các trường đầu -> duy nhất trong cả hai file
    for n in range(1, len(scal) + 1):
        if ok(scal[:n]):
            return scal[:n]

    # 4) bất đắc dĩ: toàn bộ scalar (có thể trùng -> dedup #n)
    return scal


def _make_key(item: dict, fields):
    parts = [f"{f}={item.get(f)}" for f in fields if f in item]
    return "[" + ";".join(parts) + "]" if parts else f"[#{stable_hash(item)}]"


def _shallow_map(items, fields, path):
    out = {}
    for it in items:
        out[dedup_key(out, _make_key(it, fields))] = it
    return out


def keyize_pair(a, b, path=""):
    """Trả (ka, kb): 2 cây đã keyed, khóa nhất quán giữa A và B."""
    if isinstance(a, dict) and isinstance(b, dict):
        ka, kb = {}, {}
        for k in a.keys() | b.keys():
            va, vb = a.get(k, _MISSING), b.get(k, _MISSING)
            p = f"{path}/{k}"
            if va is _MISSING:
                kb[k] = keyize_solo(vb, p)
            elif vb is _MISSING:
                ka[k] = keyize_solo(va, p)
            else:
                ka[k], kb[k] = keyize_pair(va, vb, p)
        return ka, kb

    if _is_obj_list(a) and _is_obj_list(b):
        fields = detect_key_fields(a, b, path)
        _chosen_keys[path] = fields
        ma = _shallow_map(a, fields, path)
        mb = _shallow_map(b, fields, path)
        ka, kb = {}, {}
        for k in ma.keys() | mb.keys():
            p = f"{path}/{k}"
            if k in ma and k in mb:
                ka[k], kb[k] = keyize_pair(ma[k], mb[k], p)
            elif k in ma:
                ka[k] = keyize_solo(ma[k], p)
            else:
                kb[k] = keyize_solo(mb[k], p)
        return ka, kb

    # leaf-list hoặc lệch kiểu -> xử lý độc lập
    return keyize_solo(a, path), keyize_solo(b, path)


def keyize_solo(node, path=""):
    """Keyize 1 cây độc lập (list chỉ có ở 1 phía)."""
    if isinstance(node, dict):
        return {k: keyize_solo(v, f"{path}/{k}") for k, v in node.items()}
    if _is_obj_list(node):
        fields = detect_key_fields(node, [], path)
        _chosen_keys.setdefault(path, fields)
        m = _shallow_map(node, fields, path)
        return {k: keyize_solo(v, f"{path}/{k}") for k, v in m.items()}
    return node   # scalar hoặc leaf-list
