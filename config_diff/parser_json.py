"""Parser NETCONF/YANG JSON -> IR thô (giữ nguyên list, keyize làm sau)."""

import json


def parse_json(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    return doc.get("data", doc)  # cả HAAMF01/HKAMF01 đều bọc trong "data"
