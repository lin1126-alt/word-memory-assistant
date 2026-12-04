# 单词记忆助手

艾宾浩斯记忆法背单词工具，Windows 桌面应用，Python + tkinter + SQLite 实现，**完全离线**，不需要联网也不需要账号。

## 直接下载

[**单词记忆助手 v3.0**](https://github.com/lin1126-alt/word-memory-assistant/releases/latest)
—— 免安装，双击运行。

直链：
https://github.com/lin1126-alt/word-memory-assistant/releases/download/v3.0/WordMemoryAssistant-v3.0.exe

> 首次启动 2–4 秒（单文件自解压）。学习数据保存在 exe 同级的 `data/` 目录，
> 换电脑时把整个文件夹一起拷走，进度就跟着走。

## 功能

- **三关制学习** —— 自评 → 看词选义 → 看义选词，三关全过才算通关。
  单词右侧三个圆点逐关点亮；三关不连考，过一关就排回队列换个词再考。
- **艾宾浩斯调度** —— 7 级记忆等级，答错降级、答对逐级拉开复习间隔。
- **多词书** —— 每本词书一个学习单元，进度互相独立，支持 CSV 导入与切换。
- **每日目标按通关数算** —— 词不固定、词数固定；没通关的词留到明天从剩余关卡继续。
- **首页** —— 毛玻璃卡片 + 云海背景，支持最大化与 `F11` 无边框全屏。
- **单词发音** —— 调 Windows 自带 SAPI，点音标旁喇叭或按 `F2`。
- **学习统计** —— 正确率、等级分布、近 7 天学习量。

## 从源码运行

```bash
pip install pillow pywin32
python v3-完整版/main.py
```

## 打包成 exe

```bash
cd v3-完整版
python -m PyInstaller --noconfirm --onefile --windowed ^
  --name "单词记忆助手" --icon "app.ico" ^
  --hidden-import win32com.client --hidden-import pythoncom ^
  --exclude-module numpy ^
  --add-data "seed_words.csv;." --add-data "app.ico;." ^
  --add-data "assets;assets" --distpath "发布" main.py
```

`--exclude-module numpy` 能省掉约 12 MB，不加也不影响功能。

## 测试

```bash
cd v3-完整版
python -m unittest test_db test_scheduler
```

50 个用例，覆盖等级升降、队列拆分、词书隔离、旧库迁移、每日目标计算等。

## 目录结构

```
v3-完整版/
├── main.py            入口
├── ui.py              主窗口 + 底部导航
├── home.py            首页（毛玻璃卡片）
├── study.py           学习页（三关制）
├── books_page.py      词书列表
├── book_detail.py     词书详情（词表）
├── stats.py           统计页
├── settings_page.py   设置页
├── db.py              数据层（SQLite）
├── scheduler.py       艾宾浩斯算法
├── speaker.py         SAPI 语音合成
├── glass.py           毛玻璃渲染（Pillow）
├── widgets.py         自绘控件
├── theme.py / dpi.py  配色与缩放
└── assets/bg.jpg      首页背景
```

## 说明

CSV 词书格式：`word,phonetic,meaning,example` 四列，后两列可省略，编码 UTF-8 或 GBK 均可。

导入的第三方词库涉及版权，未包含在本仓库中。
