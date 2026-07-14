"""IR (Intermediate Representation) + tiện ích dùng chung cho mọi parser.

IR quy về dict/list/scalar Python:
  - scalar (str/int/bool/None)        : leaf
  - list                              : leaf-list (đã sort)
  - dict {field -> node}              : container
  - dict {"[name=x]" -> node}         : list-of-object đã keyed
"""

import hashlib
import json

from . import config_rules


def stable_hash(obj) -> str:
    """Hash ổn định của một node IR (không phụ thuộc thứ tự key)."""
    blob = json.dumps(obj, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha1(blob.encode("utf-8")).hexdigest()[:10]


def _compose(item: dict, fields) -> str:
    parts = [f"{f}={item[f]}" for f in fields if f in item]
    return "[" + ";".join(parts) + "]" if parts else ""


def list_key(item: dict, path: str) -> str:
    """Sinh khóa định danh ổn định cho 1 phần tử list-of-object.

    Ưu tiên: rule đặc biệt -> field quy ước (name/id/...) -> khóa tổ hợp
    toàn bộ scalar -> hash nội dung.
    """
    # 1) rule đặc biệt theo đuôi path
    for suffix, fields in config_rules.SPECIAL_KEYS.items():
        if path.endswith(suffix):
            composed = _compose(item, fields)
            if composed:
                return composed

    # 2) field quy ước phổ biến
    for k in config_rules.DEFAULT_KEY_FIELDS:
        if k in item and not isinstance(item[k], (dict, list)):
            return f"[{k}={item[k]}]"

    # 3) khóa tổ hợp = toàn bộ trường scalar
    scalars = {k: v for k, v in item.items() if not isinstance(v, (dict, list))}
    if scalars:
        return "[" + ";".join(f"{k}={scalars[k]}" for k in sorted(scalars)) + "]"

    # 4) bất đắc dĩ: hash toàn bộ nội dung
    return f"[#{stable_hash(item)}]"


def dedup_key(container: dict, key: str) -> str:
    """Nếu key đã tồn tại, gắn hậu tố #n để không mất dữ liệu."""
    if key not in container:
        return key
    n = 1
    while f"{key}#{n}" in container:
        n += 1
    return f"{key}#{n}"


def lists_to_maps(node, path=""):
    """Duyệt IR thô: mọi list-of-object -> map keyed. Dùng chung 2 parser."""
    if isinstance(node, dict):
        return {k: lists_to_maps(v, f"{path}/{k}") for k, v in node.items()}
    if isinstance(node, list):
        if node and all(isinstance(x, dict) for x in node):
            out: dict = {}
            for item in node:
                item_ir = lists_to_maps(item, path)
                key = dedup_key(out, list_key(item, path))
                out[key] = item_ir
            return out
        # leaf-list scalar -> sort để bỏ khác biệt thứ tự
        return sorted((lists_to_maps(x, path) for x in node), key=repr)
    return node


def count_leaves(node) -> int:
    """Đếm số leaf trong IR (phục vụ kiểm chứng parser)."""
    if isinstance(node, dict):
        return sum(count_leaves(v) for v in node.values())
    if isinstance(node, list):
        return sum(count_leaves(v) for v in node) if node else 1
    return 1
