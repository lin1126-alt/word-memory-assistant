"""DPI 感知层。

Windows 在 125% / 150% 缩放的屏幕上，会把「非 DPI 感知」程序整个窗口按位图放大，
导致所有文字发虚。解决办法是进程启动时就声明「我自己会处理高分屏」，
然后按实际 DPI 缩放所有尺寸与字号。

本模块必须在创建 Tk 窗口之前被导入。
"""

import ctypes
import sys


def _enable_dpi_awareness():
    if sys.platform != "win32":
        return
    try:
        # 2 = PER_MONITOR_AWARE_V2，Windows 10 1703+ 支持
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
        return
    except Exception:
        pass
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def _query_scale():
    """返回屏幕缩放系数：96 DPI 为 1.0，150% 缩放为 1.5。"""
    if sys.platform != "win32":
        return 1.0
    try:
        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32
        user32.GetDC.restype = ctypes.c_void_p
        user32.GetDC.argtypes = [ctypes.c_void_p]
        user32.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        gdi32.GetDeviceCaps.argtypes = [ctypes.c_void_p, ctypes.c_int]

        hdc = user32.GetDC(None)
        if not hdc:
            return 1.0
        dpi = gdi32.GetDeviceCaps(hdc, 88)  # LOGPIXELSX
        user32.ReleaseDC(None, hdc)
        if dpi and dpi > 0:
            return round(dpi / 96.0, 2)
    except Exception:
        pass
    return 1.0


_enable_dpi_awareness()

#: 当前屏幕缩放系数，1.0 / 1.25 / 1.5 / 2.0
SCALE = _query_scale()


def px(value):
    """把设计稿上的像素值换算成当前屏幕的物理像素。"""
    return int(round(value * SCALE))
