"""生成应用图标 app.ico（256x256，圆角蓝底 + 白色 W）。

用 GDI 绘制到 32 位 DIB，再按 ICO 格式封装，不依赖 Pillow。
"""

import ctypes
import struct
from ctypes import wintypes

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32

SIZE = 256
RADIUS = 58


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER),
                ("bmiColors", wintypes.DWORD * 3)]


class RECT(ctypes.Structure):
    _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG),
                ("right", wintypes.LONG), ("bottom", wintypes.LONG)]


user32.GetDC.restype = wintypes.HDC
user32.GetDC.argtypes = [ctypes.c_void_p]
user32.ReleaseDC.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateDIBSection.restype = wintypes.HBITMAP
gdi32.CreateDIBSection.argtypes = [wintypes.HDC,
                                   ctypes.POINTER(BITMAPINFO), wintypes.UINT,
                                   ctypes.POINTER(ctypes.c_void_p),
                                   wintypes.HANDLE, wintypes.DWORD]
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.CreateFontW.restype = wintypes.HFONT
gdi32.CreateFontW.argtypes = [ctypes.c_int] * 5 + [wintypes.DWORD] * 8 + \
                             [ctypes.c_wchar_p]
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteDC.argtypes = [wintypes.HDC]
gdi32.SetTextColor.argtypes = [wintypes.HDC, wintypes.DWORD]
gdi32.SetBkMode.argtypes = [wintypes.HDC, ctypes.c_int]
user32.DrawTextW.argtypes = [wintypes.HDC, ctypes.c_wchar_p, ctypes.c_int,
                             ctypes.POINTER(RECT), wintypes.UINT]

BG = (0x4C, 0x6F, 0xFF)   # 以 RGB 记录，写入时转 BGRA


def inside_round_rect(x, y, w=SIZE, h=SIZE, r=RADIUS):
    cx = min(max(x, r), w - r)
    cy = min(max(y, r), h - r)
    dx, dy = x - cx, y - cy
    return dx * dx + dy * dy <= r * r


def build_pixels():
    hdc = user32.GetDC(None)
    memdc = gdi32.CreateCompatibleDC(hdc)

    bmi = BITMAPINFO()
    bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    bmi.bmiHeader.biWidth = SIZE
    bmi.bmiHeader.biHeight = -SIZE          # top-down
    bmi.bmiHeader.biPlanes = 1
    bmi.bmiHeader.biBitCount = 32
    bmi.bmiHeader.biCompression = 0

    bits = ctypes.c_void_p()
    hbmp = gdi32.CreateDIBSection(memdc, ctypes.byref(bmi), 0,
                                  ctypes.byref(bits), None, 0)
    gdi32.SelectObject(memdc, hbmp)

    # 先把整块内存清零（全透明）
    ctypes.memset(bits, 0, SIZE * SIZE * 4)

    # 手动铺圆角矩形底色，alpha 一并写进去（GDI 填充不会改 alpha）
    buf = bytearray(SIZE * SIZE * 4)
    b, g, r = BG[2], BG[1], BG[0]
    for y in range(SIZE):
        for x in range(SIZE):
            if inside_round_rect(x, y):
                i = (y * SIZE + x) * 4
                buf[i] = b
                buf[i + 1] = g
                buf[i + 2] = r
                buf[i + 3] = 255
    ctypes.memmove(bits, bytes(buf), len(buf))

    # GDI 画白色 W（抗锯齿），再把这一层像素的 alpha 补成不透明
    hfont = gdi32.CreateFontW(-140, 0, 0, 0, 700, 0, 0, 0, 1, 0, 0, 2, 0,
                              "Segoe UI")
    gdi32.SelectObject(memdc, hfont)
    gdi32.SetTextColor(memdc, 0x00FFFFFF)
    gdi32.SetBkMode(memdc, 1)  # TRANSPARENT
    rect = RECT(0, -6, SIZE, SIZE - 6)
    user32.DrawTextW(memdc, "W", 1, ctypes.byref(rect),
                     0x00000001 | 0x00000004 | 0x00000020)  # CENTER|VCENTER|SINGLELINE

    raw = bytearray(ctypes.string_at(bits, SIZE * SIZE * 4))
    for i in range(0, len(raw), 4):
        if raw[i + 3] == 0:
            # 圆角外：保持透明
            if not inside_round_rect((i // 4) % SIZE, (i // 4) // SIZE):
                continue
        if raw[i + 3] == 0:
            # 圆角内但 alpha 为 0 —— 说明是 GDI 画上去的文字
            raw[i] = 255
            raw[i + 1] = 255
            raw[i + 2] = 255
            raw[i + 3] = 255

    gdi32.DeleteObject(hfont)
    gdi32.DeleteObject(hbmp)
    gdi32.DeleteDC(memdc)
    user32.ReleaseDC(None, hdc)
    return bytes(raw)


def write_ico(path, pixels):
    # ICO 内的 BMP 是 bottom-up，需要按行翻转
    rows = [pixels[y * SIZE * 4:(y + 1) * SIZE * 4]
            for y in range(SIZE - 1, -1, -1)]
    xor = b"".join(rows)

    mask_stride = ((SIZE + 31) // 32) * 4
    mask = b"\x00" * (mask_stride * SIZE)

    header = struct.pack("<IiiHHIIiiII", 40, SIZE, SIZE * 2, 1, 32, 0,
                         len(xor) + len(mask), 0, 0, 0, 0)
    image = header + xor + mask

    icondir = struct.pack("<HHH", 0, 1, 1)
    entry = struct.pack("<BBBBHHII", 0, 0, 0, 0, 1, 32, len(image), 22)
    with open(path, "wb") as f:
        f.write(icondir + entry + image)


if __name__ == "__main__":
    data = build_pixels()
    write_ico("app.ico", data)
    import os
    print("app.ico", os.path.getsize("app.ico"), "bytes")
