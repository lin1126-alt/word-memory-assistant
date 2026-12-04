# 单词记忆助手

基于**艾宾浩斯遗忘曲线**的 Python 桌面背单词程序，作为 Python 课程设计作品。

用 tkinter 做界面、SQLite 做持久化、标准库自带组件手绘统计图表，**不依赖任何第三方库**，拷到任何装有 Python 的电脑上都能直接运行。

---

## 一、运行方式

### 方式一：双击启动

双击目录下的 `启动.bat`。

脚本会先检测当前 Python 是否带有 `tkinter`：如果缺失，窗口会停住并给出提示，不会一闪而过。

如果提示找不到 Python，用记事本打开 `启动.bat`，把 `set "PY=..."` 那一行的路径改成自己电脑上 `python.exe` 的位置，例如：

```
set "PY=C:\Users\你的用户名\AppData\Local\Programs\Python\Python312\python.exe"
```

> 注意：必须使用包含 `tkinter` 的 Python。部分精简版 / 微软商店版 Python 没有这个模块，运行时会报 `No module named 'tkinter'`。Python 官网安装包默认勾选 "tcl/tk and IDLE"，装上即可。

### 方式二：命令行

```bash
cd 项目目录
python main.py
```

首次运行会自动建库，并从 `seed_words.csv` 导入 56 个示例单词，打开即可演示。

---

## 二、功能

| 模块 | 功能 |
| --- | --- |
| 今日学习 | 卡片式背单词，先默念再看答案，认识/不认识各影响下次复习时间 |
| 词库管理 | 搜索、新增、双击编辑、批量删除、CSV 批量导入 |
| 学习统计 | 词库总量、今日复习量、正确率、最近 7 天柱状图、记忆等级分布 |

**快捷键**（学习页生效）：

- `空格` / `回车`：显示答案
- `1` / `→`：认识
- `2` / `←`：不认识

---

## 三、核心算法：艾宾浩斯调度

每个单词有一个 0~6 的记忆等级，等级决定下次复习的间隔：

| 等级 | 称呼 | 复习间隔 |
| --- | --- | --- |
| 0 | 新词 | 1 天 |
| 1 | 第 1 阶 | 2 天 |
| 2 | 第 2 阶 | 4 天 |
| 3 | 第 3 阶 | 7 天 |
| 4 | 第 4 阶 | 15 天 |
| 5 | 第 5 阶 | 30 天 |
| 6 | 第 6 阶 | 60 天 |

规则：

- **答对**：等级 +1（最高停在 6 阶），下次复习时间按新等级的间隔往后推
- **答错**：等级 -1（最低为 0），下次复习时间提前

答错时只降一级、不清零，是为了避免一次手误把长期记忆记录全部作废。

代码位置：`scheduler.py`，纯无状态方法，可独立单元测试。

**每日新词上限 20 个**，存在 `settings` 表里（键名 `daily_new`），可以直接改数据库或改 `db.py` 里的默认值。

---

## 四、目录结构

```
python课设/
├── main.py            程序入口：建库、导入示例词库、启动界面
├── ui.py              主窗口、侧栏导航、今日学习页
├── manage.py          词库管理页（Treeview 列表与增删改）
├── stats.py           学习统计页
├── charts.py          Canvas 手绘柱状图 / 条形图 / 进度条
├── widgets.py         通用按钮、卡片、输入框、编辑对话框
├── theme.py           统一配色与字体常量
├── db.py              数据访问层（全部 SQL 集中在这里）
├── scheduler.py       艾宾浩斯调度算法
├── test_scheduler.py  算法单元测试（10 个用例）
├── test_db.py         数据层单元测试（20 个用例）
├── seed_words.csv     示例词库（56 个四级词）
├── 启动.bat           一键运行
└── data/words.db      运行时自动生成的数据库
```

分层关系：`界面层（ui / manage / stats / charts / widgets）` → `数据层（db）` → `SQLite`，界面层不出现任何 SQL 语句；算法逻辑单独放在 `scheduler`，被两侧共同调用。

---

## 五、数据库设计

```sql
words        -- 单词主表
  id, word(唯一), phonetic, meaning, example,
  level, due_date, total_right, total_wrong, created_at

review_log   -- 每次作答的流水记录，用于统计
  id, word_id(外键), reviewed_at, correct, level_before, level_after

settings     -- 可调参数
  key, value
```

外键开启 `PRAGMA foreign_keys = ON`，删除单词时相关复习记录级联删除。

今日复习量、正确率、7 天趋势、等级分布全部由 `review_log` 实时聚合，不存冗余统计字段。

---

## 六、CSV 导入格式

支持三种列数，首行有表头会自动跳过：

```csv
word,phonetic,meaning,example
abandon,/əˈbændən/,放弃；抛弃,Do not abandon your plan.
```

- 四列：单词、音标、释义、例句
- 三列：单词、音标、释义
- 两列：单词、释义

文件编码支持 UTF-8 和 GBK，重复单词自动跳过并计数。

---

## 七、运行测试

```bash
python -m unittest test_scheduler test_db -v
```

共 30 个用例，覆盖：等级升降与边界封顶、复习日期计算、重复单词校验、复习队列的每日新词限额、答对后当天不再出现、统计聚合、CSV 导入去重。

---

## 八、可以写进报告的技术点

1. **面向对象分层**：`Database` 封装全部持久化操作，界面类只调用方法；`EbbinghausScheduler` 无状态、可测试。
2. **算法设计**：状态机式的等级升降 + 间隔表，配合每日新词限额，形成完整的调度策略。
3. **GUI 编程**：`grid` / `pack` 两种布局管理器配合使用；`bind_all` 实现全局快捷键并排除输入框；`after` 实现答题后的延时切卡。
4. **自绘图表**：不引入 matplotlib，用 `Canvas` 的 `create_line` / `create_polygon`（平滑多边形做圆角矩形）绘制柱状图、条形图和进度条，并处理窗口缩放时的重绘。
5. **数据完整性**：SQLite 唯一约束防重复、外键级联删除、事务保证"更新等级 + 写流水"的原子性。
6. **异常处理**：日期解析失败、文件编码识别失败、单词重复、用户取消对话框等分支均有处理。

---

## 九、已知限制

- 窗口最小尺寸 980×680，再小会出现内容挤压（tkinter 不做自动缩放）。
- 单词按录入顺序出题，未做随机打乱。
- 数据存本地单文件 `data/words.db`，换电脑需一起拷走。
