"""主窗口：深色侧栏 + 内容区，负责页面切换与全局快捷键。"""

import os
import sys
import tkinter as tk
from tkinter import ttk

from dpi import px, SCALE
from theme import (BG, SURFACE, NAV_BG, TEXT, TEXT_2, TEXT_3, TEXT_INVERSE,
                   PRIMARY, BORDER, F_H1, F_SMALL, font, font_en)
from widgets import NavItem, round_rect
from db import Database


class App(tk.Tk):

    def __init__(self, db=None):
        super().__init__()
        self.db = db or Database()
        self.title("单词记忆助手 · 艾宾浩斯记忆法")
        self.geometry("%dx%d" % (px(1080), px(730)))
        self.minsize(px(1020), px(700))
        self.configure(bg=BG)

        # ttk 内部度量（行高、内边距）走 Tk 的 scaling，必须按屏幕 DPI 校准，
        # 否则 Treeview 这类原生控件里的文字会被按 96dpi 排版后再拉伸，显得发虚
        try:
            self.tk.call("tk", "scaling", 96.0 * SCALE / 72.0)
        except Exception:
            pass

        self.pages = {}
        self.current = None
        self.nav_items = {}

        self._init_style()
        self._build_sidebar()
        self._apply_icon()

        self.content = tk.Frame(self, bg=BG)
        self.content.pack(side="right", fill="both", expand=True)

        self.show_page("study")
        self.bind_all("<Key>", self._on_key)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------ 样式

    def _apply_icon(self):
        try:
            base = getattr(sys, "_MEIPASS",
                           os.path.dirname(os.path.abspath(__file__)))
            ico = os.path.join(base, "app.ico")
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
        style.map("Words.Treeview.Heading",
                  background=[("active", SURFACE)])
        style.map("Words.Treeview",
                  background=[("selected", "#EAF0FF")],
                  foreground=[("selected", TEXT)])
        style.configure("Words.Vertical.TScrollbar", background="#DCE3F0",
                        troughcolor=SURFACE, borderwidth=0, arrowsize=px(11),
                        width=px(10))

    # ------------------------------------------------------------------ 侧栏

    def _build_sidebar(self):
        bar = tk.Frame(self, bg=NAV_BG, width=px(208))
        bar.pack(side="left", fill="y")
        bar.pack_propagate(False)

        logo = tk.Canvas(bar, bg=NAV_BG, highlightthickness=0, bd=0,
                         height=px(92))
        logo.pack(fill="x")

        def paint_logo(_event=None):
            logo.delete("all")
            round_rect(logo, px(20), px(26), px(56), px(62), px(11),
                       fill=PRIMARY, outline="")
            logo.create_text(px(38), px(44), text="W", fill=TEXT_INVERSE,
                             font=font_en(17, True))
            logo.create_text(px(68), px(36), text="单词记忆", anchor="w",
                             fill=TEXT_INVERSE, font=font(14, True))
            logo.create_text(px(68), px(56), text="Ebbinghaus", anchor="w",
                             fill="#6C7A93", font=font_en(9))

        logo.bind("<Configure>", paint_logo)
        paint_logo()

        wrap = tk.Frame(bar, bg=NAV_BG)
        wrap.pack(fill="x", padx=px(12), pady=(px(8), 0))

        for key, text, icon in (("study", "今日学习", "book"),
                                ("manage", "词库管理", "list"),
                                ("stats", "学习统计", "chart")):
            item = NavItem(wrap, text, icon,
                           lambda k=key: self.show_page(k), width=184)
            item.pack(fill="x", pady=(0, px(4)))
            self.nav_items[key] = item

        footer = tk.Frame(bar, bg=NAV_BG)
        footer.pack(side="bottom", fill="x", padx=px(20), pady=px(20))
        tk.Frame(footer, bg="#232D40", height=1).pack(fill="x",
                                                      pady=(0, px(12)))
        self.footer_label = tk.Label(footer, text="", bg=NAV_BG,
                                     fg="#6C7A93", font=font(10),
                                     justify="left", anchor="w")
        self.footer_label.pack(anchor="w")
        self._update_footer()

    def _update_footer(self):
        try:
            total = self.db.total_count()
            due = self.db.count_due_review()
            self.footer_label.config(
                text="词库 %d 词\n今日待复习 %d 词" % (total, due))
        except Exception:
            pass

    # ---------------------------------------------------------------- 页面

    def show_page(self, name):
        if name not in self.pages:
            from study import StudyPage
            from manage import ManagePage
            from stats import StatsPage
            classes = {"study": StudyPage, "manage": ManagePage,
                       "stats": StatsPage}
            self.pages[name] = classes[name](self.content, self)

        for page in self.pages.values():
            page.pack_forget()

        page = self.pages[name]
        page.pack(fill="both", expand=True)
        page.on_show()
        self.current = name

        for key, item in self.nav_items.items():
            item.set_active(key == name)
        self._update_footer()

    # -------------------------------------------------------------- 快捷键

    def _on_key(self, event):
        if self.current != "study":
            return None
        if event.widget.winfo_class() in ("Entry", "Text", "TEntry"):
            return None
        page = self.pages.get("study")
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
        return None

    def _on_close(self):
        self.db.close()
        self.destroy()
