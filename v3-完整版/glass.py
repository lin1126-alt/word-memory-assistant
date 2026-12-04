"""毛玻璃渲染：把背景图对应区域做模糊 + 白色叠加 + 圆角，生成卡片底图。

tkinter 没有真正的半透明，所以“玻璃”只能是预渲染好的位图。
本模块用 Pillow 一次性生成，之后直接当 PhotoImage 使用，不参与交互。
"""

import os

from PIL import Image, ImageDraw, ImageFilter, ImageTk

from dpi import px


class GlassRenderer:
    """管理背景图与玻璃卡片的渲染缓存。"""

    def __init__(self, bg_path, width, height):
        self.size = (int(width), int(height))
        self._source = Image.open(bg_path).convert("RGB")
        self._cover = self._make_cover(self._source, *self.size)
        self._cache = {}
        self._photos = {}   # 持有引用，防止 PhotoImage 被回收

    def resize(self, width, height):
        """窗口尺寸变化时重算背景裁剪，并清掉旧的玻璃缓存。"""
        size = (int(width), int(height))
        if size == self.size:
            return False
        self.size = size
        self._cover = self._make_cover(self._source, *size)
        self._photos.clear()
        return True

    # ------------------------------------------------------------------ 背景

    @staticmethod
    def _make_cover(img, width, height):
        """等比缩放并居中裁剪，铺满目标尺寸。"""
        ratio = max(width / float(img.width), height / float(img.height))
        new_size = (max(1, int(img.width * ratio + 0.5)),
                    max(1, int(img.height * ratio + 0.5)))
        img = img.resize(new_size, Image.LANCZOS)
        left = (new_size[0] - width) // 2
        top = (new_size[1] - height) // 2
        return img.crop((left, top, left + width, top + height))

    def background(self):
        """整窗背景图。"""
        key = "bg"
        if key not in self._photos:
            self._photos[key] = ImageTk.PhotoImage(self._cover)
        return self._photos[key]

    def background_darkened(self, factor=0.82):
        """压暗一档，让上面的白色文字更清楚。"""
        key = "bg_dark"
        if key not in self._photos:
            img = self._cover.point(lambda v: int(v * factor))
            self._photos[key] = ImageTk.PhotoImage(img)
        return self._photos[key]

    # ------------------------------------------------------------------ 玻璃

    def glass(self, box, radius=18, blur=22, alpha=120, tint=(255, 255, 255)):
        """生成指定矩形区域的毛玻璃图（带圆角与透明外角）。

        box     : (x1, y1, x2, y2) 相对窗口的位置与大小
        radius  : 圆角半径（像素）
        blur    : 背景模糊半径
        alpha   : 白色叠加的不透明度 0-255
        """
        key = (tuple(box), radius, blur, alpha, tuple(tint))
        if key in self._photos:
            return self._photos[key]

        x1, y1, x2, y2 = [int(v) for v in box]
        w, h = max(1, x2 - x1), max(1, y2 - y1)

        crop = self._cover.crop((x1, y1, x2, y2))
        crop = crop.filter(ImageFilter.GaussianBlur(blur))

        base = crop.convert("RGBA")
        overlay = Image.new("RGBA", (w, h), tuple(tint) + (alpha,))
        base.alpha_composite(overlay)

        mask = Image.new("L", (w, h), 0)
        ImageDraw.Draw(mask).rounded_rectangle(
            [0, 0, w - 1, h - 1], radius=max(0, int(radius)), fill=255)
        base.putalpha(mask)

        if len(self._photos) > 24:      # 拖拽窗口会不断产生新尺寸，别让缓存无限涨
            self._photos.clear()
        photo = ImageTk.PhotoImage(base)
        self._photos[key] = photo
        return photo

    # ------------------------------------------------------------------ 其它

    def circle_avatar(self, size=52, bg=(255, 255, 255), fg=(76, 111, 255),
                      text="W"):
        """首页左上角的圆形头像。"""
        key = ("avatar", size, bg, fg, text)
        if key in self._photos:
            return self._photos[key]

        from PIL import ImageFont
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.ellipse([0, 0, size - 1, size - 1], fill=bg + (255,))
        try:
            font = ImageFont.truetype("segoeuib.ttf", int(size * 0.46))
        except Exception:
            font = ImageFont.load_default()
        box = draw.textbbox((0, 0), text, font=font)
        tw, th = box[2] - box[0], box[3] - box[1]
        draw.text(((size - tw) / 2 - box[0], (size - th) / 2 - box[1]),
                  text, font=font, fill=fg + (255,))
        self._photos[key] = ImageTk.PhotoImage(img)
        return self._photos[key]


def load_background(assets_dir):
    """返回背景图绝对路径。"""
    for name in ("bg.jpg", "bg.png"):
        path = os.path.join(assets_dir, name)
        if os.path.exists(path):
            return path
    return None
