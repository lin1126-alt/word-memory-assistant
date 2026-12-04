"""v2 入口。

注意导入顺序：dpi 必须在任何 tkinter 相关模块之前导入，
否则 DPI 感知设置会晚于窗口创建，界面又会变糊。
"""

import dpi  # noqa: F401  （必须在最前，负责声明 DPI 感知）

import os
import sys
import traceback

# 用 --windowed 打包后没有控制台，stdout/stderr 为 None，print 会直接抛异常
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w", encoding="utf-8")
if sys.stderr is None:
    sys.stderr = sys.stdout

for _stream in (sys.stdout, sys.stderr):
    if _stream is not None and hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def resource_path(*parts):
    """打包成 exe 后，随程序打包的资源会被解压到临时目录。"""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


def user_data_dir():
    """数据库放在 exe 同级的 data 目录，保证程序关掉后数据还在。"""
    if getattr(sys, "frozen", False):
        base = os.path.dirname(sys.executable)
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, "data")


def bootstrap(db):
    seed = resource_path("seed_words.csv")
    if db.is_empty() and os.path.exists(seed):
        try:
            book_id = db.ensure_default_book()
            added, _skipped = db.import_csv(seed, book_id)
            print("已导入示例词库：%d 个单词" % added)
        except ValueError as exc:
            print("示例词库导入失败：%s" % exc)


def main():
    from db import Database
    from ui import App

    database = Database(os.path.join(user_data_dir(), "words.db"))
    bootstrap(database)
    app = App(database)
    app.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        print("\n程序异常退出，请把上面的错误信息截图反馈。")
        # --windowed 打包后没有控制台，input() 会一直卡住进程
        try:
            if sys.stdin is not None and sys.stdin.isatty():
                input("按回车键关闭…")
        except Exception:
            pass
        sys.exit(1)
