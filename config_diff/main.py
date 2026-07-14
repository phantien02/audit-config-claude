"""CLI: so sánh 2 file config, xuất báo cáo Excel + HTML.

Dùng:
  python -m config_diff.main <fileA> <fileB> [-o tiền_tố_output] [--no-filter]
                              [--only excel|html] [--verify]

Ví dụ:
  python -m config_diff.main gghk11.txt gghk17.txt -o bao_cao_gghk
  python -m config_diff.main HAAMF01_...json HKAMF01_...json -o bao_cao_amf
"""

import argparse
import os
import sys

# Console Windows mặc định cp1252 -> ép UTF-8 để in tiếng Việt không lỗi.
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except (AttributeError, ValueError):
        pass

from . import differ, ir, keyize
from .normalize import normalize
from .parser_cli import parse_cli
from .parser_json import parse_json
from .report_excel import write_excel
from .report_html import write_html


def load(path: str):
    ext = os.path.splitext(path)[1].lower()
    if ext == ".json":
        return parse_json(path)
    if ext in (".txt", ".cfg", ".conf", ".cli"):
        return parse_cli(path)
    # fallback: đoán theo nội dung
    with open(path, encoding="utf-8", errors="replace") as f:
        head = f.read(64).lstrip()
    return parse_json(path) if head.startswith("{") else parse_cli(path)


def run(file_a, file_b, out_prefix, do_filter=True, only=None, verify=False):
    print(f"[1/4] Parse:\n      A = {file_a}\n      B = {file_b}")
    raw_a, raw_b = load(file_a), load(file_b)

    if verify:
        print(f"      leaf(A) = {ir.count_leaves(raw_a):,} | leaf(B) = {ir.count_leaves(raw_b):,}")

    print("[2/5] Dò khóa list & keyize (nhất quán A↔B)…")
    keyize.reset_log()
    key_a, key_b = keyize.keyize_pair(raw_a, raw_b)
    non_trivial = {p: f for p, f in keyize.key_log().items() if f and f not in (["name"], ["id"])}
    print(f"      Đã keyize; {len(keyize.key_log())} list, "
          f"{len(non_trivial)} list dùng khóa tổ hợp/tự-dò.")
    if verify and non_trivial:
        print("      Mẫu khóa tự-dò (path -> field khóa):")
        for p, f in list(non_trivial.items())[:8]:
            print(f"        {p}  ->  {f}")

    print("[3/5] Chuẩn hóa" + (" (bật lọc key/cert/timestamp)" if do_filter else " (không lọc)"))
    if do_filter:
        a, stats_a = normalize(key_a)
        b, stats_b = normalize(key_b)
        print(f"      A: bỏ {stats_a['ignored_keys']} key nhạy cảm, "
              f"{stats_a['ignored_paths']} nhánh cert/keystore, "
              f"mask {stats_a['masked_timestamps']} timestamp")
        print(f"      B: bỏ {stats_b['ignored_keys']} key nhạy cảm, "
              f"{stats_b['ignored_paths']} nhánh cert/keystore, "
              f"mask {stats_b['masked_timestamps']} timestamp")
    else:
        a, b = key_a, key_b

    print("[4/5] So sánh ngữ nghĩa…")
    changes = differ.diff(a, b)
    differ.assign_modules(changes)
    summary = differ.summarize(changes)
    n = {"ADDED": 0, "REMOVED": 0, "CHANGED": 0}
    for c in changes:
        n[c.kind] += 1
    print(f"      Tổng {len(changes)} khác biệt — "
          f"ADDED={n['ADDED']}, REMOVED={n['REMOVED']}, CHANGED={n['CHANGED']}")
    print("      Theo module:")
    for m in sorted(summary):
        s = summary[m]
        print(f"        - {m}: +{s['ADDED']} / -{s['REMOVED']} / ~{s['CHANGED']}")

    print("[5/5] Xuất báo cáo…")
    outputs = []
    if only in (None, "excel"):
        p = write_excel(changes, out_prefix + ".xlsx", file_a, file_b)
        outputs.append(p)
    if only in (None, "html"):
        p = write_html(changes, out_prefix + ".html", file_a, file_b)
        outputs.append(p)
    for p in outputs:
        print(f"      -> {p}")
    return changes


def main(argv=None):
    ap = argparse.ArgumentParser(description="So sánh ngữ nghĩa 2 file config node mạng lõi.")
    ap.add_argument("file_a")
    ap.add_argument("file_b")
    ap.add_argument("-o", "--out", default="bao_cao_so_sanh", help="tiền tố file output")
    ap.add_argument("--no-filter", action="store_true", help="không lọc key/cert/timestamp")
    ap.add_argument("--only", choices=["excel", "html"], help="chỉ xuất 1 định dạng")
    ap.add_argument("--verify", action="store_true", help="in số leaf để kiểm chứng parser")
    args = ap.parse_args(argv)
    run(args.file_a, args.file_b, args.out,
        do_filter=not args.no_filter, only=args.only, verify=args.verify)


if __name__ == "__main__":
    main()
