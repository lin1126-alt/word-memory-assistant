"""主窗口：内容区 + 底部导航（替代 v2 的左侧栏）。"""

import os
import sys
import tkinter as tk
from tkinter import ttk

from dpi import px, SCALE
from theme import BG, SURFACE, TEXT, TEXT_3, font
from widgets import TabBar
from db import Database


def _resource(*parts):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, *parts)


class App(tk.Tk):

    def __init__(self, db=None):
        super().__init__()
        self.db = db or Database()
        self.title("单词记忆助手 · 艾宾浩斯记忆法")
        self.geometry("%dx%d" % (px(1150), px(760)))
        self.minsize(px(900), px(620))
        self.resizable(True, True)
        self.configure(bg=BG)
        self._fullscreen = False

        try:
            self.tk.call("tk", "scaling", 96.0 * SCALE / 72.0)
        except Exception:
            pass

        self.pages = {}
        self.current = None
        self._skip_new_warning = False   # 用户选择“仍要学新词”后本次不再提醒
        self._init_style()
        self._apply_icon()
        self.renderer = self._make_renderer()

        # 先 pack 底部导航，内容区再占满剩余空间
        self.tabbar = TabBar(
            self,
            (("home", "首页", "home"),
             ("books", "词书", "books"),
             ("stats", "统计", "chart"),
             ("settings", "设置", "gear")),
            self.show_page)
        self.tabbar.pack(side="bottom", fill="x")

        self.container = tk.Frame(self, bg=BG)
        self.container.pack(side="top", fill="both", expand=True)

        from speaker import Speaker
        self.speaker = Speaker()
        self.after(1200, self.speaker.warmup)

        self.show_page("home")
        self.bind_all("<Key>", self._on_key)
        self.bind_all("<F11>", self._toggle_fullscreen)
        self.bind_all("<Escape>", self._on_escape)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------ 装配

    def _make_renderer(self):
        from glass import GlassRenderer, load_background
        path = load_background(_resource("assets"))
        if not path:
            return None
        try:
            # 初始尺寸只是占位，首页第一次布局时会按真实窗口尺寸重建
            return GlassRenderer(path, px(1150), px(698))
        except Exception:
            return None

    # -------------------------------------------------------------- 全屏

    def _toggle_fullscreen(self, event=None):
        self._fullscreen = not self._fullscreen
        self.attributes("-fullscreen", self._fullscreen)
        return "break"

    def _on_escape(self, event=None):
        # Esc 只在全屏时用来退出，不要抢对话框的 Esc
        if self._fullscreen:
            self._toggle_fullscreen()
            return "break"
        return None

    def _apply_icon(self):
        try:
            ico = _resource("app.ico")
            if os.path.exists(ico):
                self.iconbitmap(ico)
        except Exception:
            pass

    def _init_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure("Words.Treeview", background=SURFACE,
                        fieldbackground=SURFACE, foreground=TEXT,
                        rowheight=px(36), borderwidth=0, font=font(12))
        style.configure("Words.Treeview.Heading", background=SURFACE,
                        foreground=TEXT_3, relief="flat",
                        font=font(11, True), padding=(px(8), px(9)))
        style.map("Words.Treeview.Heading", background=[("active", SURFACE)])
        style.map("Words.Treeview",
                  background=[("selected", "#EAF0FF")],
                  foreground=[("selected", TEXT)])
        style.configure("Words.Vertical.TScrollbar", background="#DCE3F0",
                        troughcolor=SURFACE, borderwidth=0, arrowsize=px(11),
                        width=px(10))

    # ------------------------------------------------------------------ 页面

    def show_page(self, name):
        # 还有到期没复习的词时，进新词页先提醒一次
        if name == "study_new" and not self._skip_new_warning:
            due = self.db.count_due_review(self.db.current_book_id())
            if due > 0:
                from widgets import ConfirmDialog
                go_review = ConfirmDialog.ask(
                    self, "要不要先复习？",
                    "这本词书还有 %d 个单词到期没复习。\n"
                    "先复习再学新词，记忆会更牢。" % due,
                    ok_text="先去复习", cancel_text="仍要学新词")
                if go_review:
                    name = "study_review"
                else:
                    self._skip_new_warning = True

        if name not in self.pages:
            self.pages[name] = self._create_page(name)

        # 学习页不属于导航项，此时所有 tab 都不高亮
        self._activate(name, name if name in self.tabbar.tabs else None)

    def open_book(self, book_id):
        """打开某本词书的详情页（每次重建，避免切换词书时残留旧状态）。"""
        key = ("book_detail", book_id)
        for k in list(self.pages):
            if isinstance(k, tuple):
                try:
                    self.pages[k].destroy()
                except Exception:
                    pass
                del self.pages[k]

        from book_detail import BookDetailPage
        self.pages[key] = BookDetailPage(self.container, self, book_id)
        # 详情页仍属于「词书」板块，底部导航保持高亮
        self._activate(key, "books")

    def _activate(self, key, tab):
        for page in self.pages.values():
            page.pack_forget()

        page = self.pages[key]
        page.pack(fill="both", expand=True)
        page.on_show()
        self.current = key
        self.tabbar.set_active(tab)

    def _create_page(self, name):
        if name.startswith("study_"):
            from study import StudyPage
            return StudyPage(self.container, self, name.split("_", 1)[1])
        if name == "home":
            from home import HomePage
            return HomePage(self.container, self)
        if name == "books":
            from books_page import BooksPage
            return BooksPage(self.container, self)
        if name == "stats":
            from stats import StatsPage
            return StatsPage(self.container, self)
        if name == "settings":
            from settings_page import SettingsPage
            return SettingsPage(self.container, self)
        raise KeyError(name)

    def _update_home(self):
        """词书或设置变化后，让首页的数字立刻跟上。"""
        page = self.pages.get("home")
        if page is not None:
            try:
                page.on_show()
            except Exception:
                pass

    # -------------------------------------------------------------- 快捷键

    def _on_key(self, event):
        if self.current not in ("study_review", "study_new"):
            return None
        if event.widget.winfo_class() in ("Entry", "Text", "TEntry"):
            return None
        page = self.pages.get(self.current)
        if page is None:
            return None

        key = event.keysym
        if key in ("space", "Return"):
            page.next_word()
            return "break"
        if key in ("1", "KP_1", "Right"):
            page.judge(True)
            return "break"
        if key in ("2", "KP_2", "Left"):
            page.judge(False)
            return "break"
        if key in ("3", "KP_3"):
            page.flip_choice()
            return "break"
        if key == "F2":
            page.speak_word()
            return "break"
        return None

    def _on_close(self):
        # 先断开图片引用，再收尾：Tk 销毁过程中 Pillow 的 PhotoImage
        # 若还挂在控件上，析构时可能反过来访问已销毁的解释器
        try:
            self.speaker.shutdown()
        except Exception:
            pass
        try:
            self.renderer = None
        except Exception:
            pass
        try:
            self.db.close()
        except Exception:
            pass
        try:
            self.quit()
        except Exception:
            pass
        self.destroy()
