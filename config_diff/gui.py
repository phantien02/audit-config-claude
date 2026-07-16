"""GUI Tkinter tối giản cho tool so sánh config. Lớp vỏ mỏng gọi lại main.run()."""

import contextlib
import io
import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox

from . import gui_logic
from . import main as core

_last_dir = {"value": ""}  # nhớ thư mục mở gần nhất


def _pick_file(entry_var):
    init = _last_dir["value"] or os.getcwd()
    path = filedialog.askopenfilename(
        title="Chọn file config",
        initialdir=init,
        filetypes=[("Config", "*.txt *.json"), ("Tất cả", "*.*")],
    )
    if path:
        entry_var.set(path)
        _last_dir["value"] = os.path.dirname(path)


def _pick_save(entry_var):
    init = _last_dir["value"] or os.getcwd()
    path = filedialog.asksaveasfilename(
        title="Lưu báo cáo (tên tiền tố)",
        initialdir=init,
        defaultextension="",
        filetypes=[("Tiền tố báo cáo", "*.*")],
    )
    if path:
        entry_var.set(gui_logic.derive_out_prefix(path))


def main():
    root = tk.Tk()
    root.title("So sánh config node mạng lõi (EPC/AMF)")
    root.geometry("640x300")
    root.resizable(True, False)

    va, vb, vout = tk.StringVar(), tk.StringVar(), tk.StringVar()
    v_only = tk.StringVar(value="both")   # both | excel | html
    v_filter = tk.BooleanVar(value=True)
    v_status = tk.StringVar(value="Sẵn sàng")

    pad = {"padx": 8, "pady": 4}
    frm = tk.Frame(root)
    frm.pack(fill="both", expand=True, padx=10, pady=10)

    def _row(r, label, var, cmd):
        tk.Label(frm, text=label, width=8, anchor="w").grid(row=r, column=0, **pad)
        tk.Entry(frm, textvariable=var).grid(row=r, column=1, sticky="ew", **pad)
        tk.Button(frm, text="Chọn...", command=cmd).grid(row=r, column=2, **pad)

    frm.columnconfigure(1, weight=1)
    _row(0, "File A:", va, lambda: _pick_file(va))
    _row(1, "File B:", vb, lambda: _pick_file(vb))
    _row(2, "Lưu vào:", vout, lambda: _pick_save(vout))

    opt = tk.Frame(frm)
    opt.grid(row=3, column=0, columnspan=3, sticky="w", **pad)
    tk.Label(opt, text="Xuất:").pack(side="left")
    for text, val in (("Cả Excel + HTML", "both"), ("Chỉ Excel", "excel"), ("Chỉ HTML", "html")):
        tk.Radiobutton(opt, text=text, variable=v_only, value=val).pack(side="left", padx=4)

    tk.Checkbutton(
        frm, text="Lọc key/cert/timestamp (khuyến nghị)", variable=v_filter
    ).grid(row=4, column=0, columnspan=3, sticky="w", **pad)

    btn = tk.Button(frm, text="So sánh", height=2)
    btn.grid(row=5, column=0, columnspan=3, sticky="ew", **pad)

    tk.Label(root, textvariable=v_status, anchor="w", relief="sunken").pack(
        fill="x", side="bottom"
    )

    def on_done(counts, prefix, only):
        btn.config(state="normal")
        v_status.set("Xong")
        total = sum(counts.values())
        msg = (
            f"Hoàn tất. Tổng {total} khác biệt —\n"
            f"ADDED={counts['ADDED']}, REMOVED={counts['REMOVED']}, "
            f"CHANGED={counts['CHANGED']}.\n\nMở báo cáo bây giờ?"
        )
        if messagebox.askyesno("Kết quả", msg):
            target = gui_logic.report_to_open(prefix, None if only == "both" else only)
            try:
                os.startfile(target)  # noqa: for Windows
            except OSError:
                os.startfile(os.path.dirname(os.path.abspath(prefix)) or ".")

    def on_error(exc):
        btn.config(state="normal")
        v_status.set("Lỗi")
        messagebox.showerror("Có lỗi khi so sánh", f"{exc}")

    def worker(a, b, prefix, only, do_filter):
        try:
            only_arg = None if only == "both" else only
            buf = io.StringIO()  # bản .exe --windowed có stdout=None -> hứng vào đây
            with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
                changes = core.run(a, b, prefix, do_filter=do_filter, only=only_arg)
            counts = gui_logic.summarize_counts(changes)
            root.after(0, on_done, counts, prefix, only)
        except Exception as exc:  # noqa: BLE001 — gom mọi lỗi để báo thân thiện
            root.after(0, on_error, exc)

    def on_compare():
        a, b, prefix = va.get().strip(), vb.get().strip(), vout.get().strip()
        err = gui_logic.validate_inputs(a, b, prefix)
        if err:
            messagebox.showwarning("Thiếu thông tin", err)
            return
        btn.config(state="disabled")
        v_status.set("Đang xử lý…")
        threading.Thread(
            target=worker,
            args=(a, b, prefix, v_only.get(), v_filter.get()),
            daemon=True,
        ).start()

    btn.config(command=on_compare)
    root.mainloop()


if __name__ == "__main__":
    main()
