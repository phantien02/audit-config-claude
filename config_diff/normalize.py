"""Chuẩn hóa IR: bỏ trường nhạy cảm/biến động, mask timestamp, sort leaf-list.

Trả về (ir_đã_chuẩn_hóa, thống_kê_bỏ_qua) để log ra được số trường đã lọc.
"""

from . import config_rules


def normalize(node, path="", stats=None):
    if stats is None:
        stats = {"ignored_keys": 0, "ignored_paths": 0, "masked_timestamps": 0}

    if isinstance(node, dict):
        out = {}
        for k, v in node.items():
            leaf_name = k.split("=")[0].strip("[]")   # "[name=x]" -> "name"; "status" -> "status"
            child_path = f"{path}/{k}"
            if config_rules.is_ignored_leaf(leaf_name) or config_rules.is_ignored_leaf(k):
                stats["ignored_keys"] += 1
                continue
            if config_rules.is_ignored_path(child_path):
                stats["ignored_paths"] += 1
                continue
            out[k] = normalize(v, child_path, stats)[0]
        return out, stats

    if isinstance(node, list):
        norm_items = [normalize(x, path, stats)[0] for x in node]
        return sorted(norm_items, key=repr), stats

    if config_rules.is_timestamp(node):
        stats["masked_timestamps"] += 1
        return "<IGNORED_TIMESTAMP>", stats

    return node, stats
