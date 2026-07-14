"""So sánh đệ quy 2 IR đã chuẩn hóa -> danh sách Change."""

MAX_VAL_LEN = 500


class Change:
    __slots__ = ("kind", "path", "module", "old", "new")

    def __init__(self, kind, path, old=None, new=None):
        self.kind = kind          # "ADDED" | "REMOVED" | "CHANGED"
        self.path = path
        self.module = _module_of(path)
        self.old = old
        self.new = new

    def as_row(self):
        return [self.kind, self.module, self.path, _fmt(self.old), _fmt(self.new)]


def _module_of(path: str) -> str:
    parts = [p for p in path.split("/") if p]
    return parts[0] if parts else "(root)"


def _fmt(v):
    if v is None:
        return ""
    if isinstance(v, (dict, list)):
        import json
        s = json.dumps(v, ensure_ascii=False, sort_keys=True, default=str)
    else:
        s = str(v)
    return s if len(s) <= MAX_VAL_LEN else s[:MAX_VAL_LEN] + f"… (+{len(s)-MAX_VAL_LEN} ký tự)"


def diff(a, b, path="") -> list:
    changes = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in a.keys() - b.keys():
            changes.append(Change("REMOVED", f"{path}/{k}", old=a[k]))
        for k in b.keys() - a.keys():
            changes.append(Change("ADDED", f"{path}/{k}", new=b[k]))
        for k in a.keys() & b.keys():
            changes.extend(diff(a[k], b[k], f"{path}/{k}"))
    elif isinstance(a, list) and isinstance(b, list):
        if a != b:
            changes.append(Change("CHANGED", path, old=a, new=b))
    elif a != b:
        changes.append(Change("CHANGED", path, old=a, new=b))
    return changes


def assign_modules(changes):
    """Gom nhóm 'module' tự động = segment ngay sau tiền tố path chung của mọi change.

    - CLI (đều dưới /vspgw)  -> module = sgw / pgw / cgf / shared-ip-pool-list…
    - JSON (khác module gốc) -> module = tên module YANG (ericsson-pc-mm:mm…)
    """
    if not changes:
        return
    paths = [[p for p in c.path.split("/") if p] for c in changes]
    minlen = min(len(p) for p in paths)
    common = 0
    for i in range(minlen):
        segs = {p[i] for p in paths}
        if len(segs) == 1 and any(len(p) > i + 1 for p in paths):
            common += 1
        else:
            break
    for c, p in zip(changes, paths):
        c.module = p[common] if len(p) > common else (p[-1] if p else "(root)")


def summarize(changes):
    """Đếm theo module -> {module: {ADDED, REMOVED, CHANGED}}."""
    summary = {}
    for c in changes:
        m = summary.setdefault(c.module, {"ADDED": 0, "REMOVED": 0, "CHANGED": 0})
        m[c.kind] += 1
    return summary
