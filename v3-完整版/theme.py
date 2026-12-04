"""v2 配色与字体。

设计基准是 100% 缩放下的像素尺寸，实际使用时统一走 px() / font() 换算，
这样在 125%、150% 的屏幕上既清晰又不会挤。
"""

from dpi import SCALE, px

# ------------------------------------------------------------------ 颜色

BG = "#F4F6FB"            # 页面底色
SURFACE = "#FFFFFF"       # 卡片
SURFACE_ALT = "#F8FAFE"   # 次级面板
BORDER = "#E7ECF5"        # 描边
SHADOW = "#E3E9F4"        # 卡片投影

PRIMARY = "#4C6FFF"
PRIMARY_HOVER = "#3D5CE8"
PRIMARY_PRESS = "#334ECB"
PRIMARY_SOFT = "#EDF1FE"

NAV_BG = "#131A29"        # 侧栏
NAV_ACTIVE = "#1F2B42"    # 侧栏选中项底色
NAV_TEXT = "#8593AC"
NAV_TEXT_ACTIVE = "#FFFFFF"

TEXT = "#111827"
TEXT_2 = "#5B6B85"
TEXT_3 = "#94A2B8"
TEXT_INVERSE = "#FFFFFF"

GREEN = "#0FA968"
GREEN_SOFT = "#E7F7EF"
RED = "#E14C4C"
RED_SOFT = "#FDECEC"
AMBER = "#E39428"

GRID = "#EEF2F9"

# ------------------------------------------------------------------ 字体

FONT_CN = "Microsoft YaHei UI"
FONT_EN = "Segoe UI"


def font(size, bold=False, family=FONT_CN):
    """size 是设计稿像素值；用负数表示像素单位，避免受系统字号影响。"""
    return (family, -px(size), "bold" if bold else "normal")


def font_en(size, bold=False):
    return (FONT_EN, -px(size), "bold" if bold else "normal")


# 常用组合
F_WORD = font_en(46, True)      # 学习卡片上的单词
F_H1 = font(21, True)           # 页面主标题
F_H2 = font(15, True)           # 卡片标题
F_BODY = font(13)               # 正文
F_SMALL = font(11)              # 辅助说明
F_TINY = font(10)               # 图表刻度
F_NUM = font_en(26, True)       # 数据卡数字
F_BTN = font(13, True)          # 按钮文字
