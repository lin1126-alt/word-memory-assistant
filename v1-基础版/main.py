"""程序入口：初始化数据库，首次运行导入示例词库，然后启动界面。"""

import os
import sys
import traceback

from db import Database, BASE_DIR
from ui import App

# 控制台统一按 UTF-8 输出，避免中文在不同代码页下显示为乱码
for _stream in (sys.stdout, sys.stderr):
    if _stream is not None and hasattr(_stream, "reconfigure"):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

SEED_FILE = os.path.join(BASE_DIR, "seed_words.csv")


def bootstrap(db):
    """首次运行时用 seed_words.csv 填充词库，让程序打开就能演示。"""
    if db.is_empty() and os.path.exists(SEED_FILE):
        try:
            added, _skipped = db.import_csv(SEED_FILE)
            print("已导入示例词库：%d 个单词" % added)
        except ValueError as exc:
            print("示例词库导入失败：%s" % exc)


def main():
    db = Database()
    bootstrap(db)
    app = App(db)
    app.mainloop()


if __name__ == "__main__":
    try:
        main()
    except Exception:  # 兜底：避免双击运行时窗口一闪而退
        traceback.print_exc()
        print("\n程序异常退出，请把上面的错误信息截图反馈。")
        input("按回车键关闭…")
        sys.exit(1)
