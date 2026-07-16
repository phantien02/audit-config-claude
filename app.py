"""Điểm vào cho bản đóng gói .exe (PyInstaller).

- Không có tham số dòng lệnh -> mở GUI.
- Có tham số -> chạy chế độ CLI (dùng lại config_diff.main) để bản .exe cũng
  chạy được không cần giao diện (tiện tự động hóa / kiểm thử).
"""

import sys


def main():
    if len(sys.argv) > 1:
        import contextlib
        import io

        from config_diff.main import main as cli_main

        # Bản --windowed có sys.stdout/stderr = None -> hứng vào buffer để các
        # lệnh print() trong pipeline không gây lỗi khi chạy chế độ CLI.
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            cli_main()
    else:
        from config_diff.gui import main as gui_main

        gui_main()


if __name__ == "__main__":
    main()
