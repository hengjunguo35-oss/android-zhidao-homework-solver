---
name: android-zhidao-homework-solver
description: 通过 USB ADB 在安卓手机“知到/智慧树”App 中完成任意课程的作业、章节测试和单元测试。包含设备发现、进入课程作业列表、截图/OCR 读题、选项定位、点选验证、题卡核对、交卷、查分、查看对错和重做复核的完整流程与可直接运行的脚本；不依赖固定设备型号、账号、网络或具体课程。需要本机 Python、ADB 和一个能查看截图的 Agent。仅用于用户授权的账号与课程，不绕过登录、图形验证码、支付或监考考试。
whenToUse: 用户要求通过电脑控制 USB 连接的安卓手机，在知到/智慧树 App 中完成或核对某门课程的作业、章节测试/单元测试，或者对已提交的作业重做错题时使用。
metadata:
  version: "1.0.0"
  display_name: "安卓手机·知到作业与单元测试"
---

# 安卓手机 · 知到/智慧树作业与单元测试自动作答

本技能让 Agent 用 ADB 操控一台已授权的安卓手机，在“知到/智慧树”App 里逐题完成课程作业并交卷。核心是**截图 → 读题 → 按内容判断答案 → 定位选项 → 点选并确认 → 题卡核对 → 交卷 → 查分**的闭环，不依赖某台手机、某个账号、某个网络或某门课程。

> 先确认用户授权和课程规则。只操作用户指定的那门课程；不要碰其他课程，不要处理登录密码、短信验证码、图形验证码或支付，不要用于闭卷监考考试。遇到这些情况让用户处理。

## 0. 执行前检查

1. **设备**：安卓手机已开启“开发者选项”和“USB 调试”，数据线支持数据传输，手机弹窗已选择“允许 USB 调试”。
2. **电脑**：ADB 已安装且 `adb start-server` 成功；Python 3.9+ 可用。`find_options.py` 需要 Pillow：
   ```powershell
   python -m pip install -r scripts/requirements.txt
   ```
   也可以先不装，只要 Agent 自己能看图，OCR 和选项定位脚本只是可选加速。Windows 终端如出现中文乱码，先设置 `$env:PYTHONIOENCODING='utf-8'`（或 `chcp 65001`）再运行 Python 脚本。
3. **能看图**：Agent 需要能查看截图（例如 `read_image`）。没有视觉能力时，让用户提供题目文字或改用有视觉能力的环境；不要只凭 OCR 猜“对/错”或复杂选项。
4. **目标**：向用户确认要做的课程、要做的范围（全部单元测试/作业，还是指定章节）以及是否要求补到满分。默认把“所有可用作业提交完成”作为完成标准，不默认反复刷分。

在技能目录下执行，示例中带 `work/` 的路径由 Agent 在仓库外创建（截图可能含姓名、学号、成绩等信息，**不要放进技能仓库**）：

```powershell
# 查看设备；只有一台可用设备时会自动选中
python scripts/adb_ui.py devices

# 截图（输出到 work 目录，自行创建）
New-Item -ItemType Directory -Force work | Out-Null
python scripts/adb_ui.py shot work/current.png

# Windows OCR（可选）
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/ocr.ps1 -Path work/current.png
```

多台设备同时连接时，用 `--serial <设备号>`（放在 action 之前）或设置环境变量 `ANDROID_SERIAL`。脚本不能连接本机 ADB 服务时，先运行 `adb start-server`。

## 1. 页面地图与进入路径

- App 包名：`com.able.wisdomtree`（知到/智慧树）。启动：
  ```powershell
  python scripts/adb_ui.py startapp com.able.wisdomtree
  ```
- 主页面底部标签：“学习”“对话”“我的”。进入待做作业：
  1. 底部点“学习”。
  2. 在“我的课程”里找到目标课程卡片；卡片不一定在当前屏，先向上滑动课程列表，用截图确认课程名。
  3. 点该课程卡片下方的“作业考试”。会进入作业列表（通常是 `ExamActivity`）。
  4. 列表顶部有“未上交 / 已上交”标签；顶部或卡片上会显示“作业”、章节名、总分和分数。
- 有的作业需要先点“确定”/“温馨提示”；先截图看清按钮文字，不要凭固定坐标乱点。
- 期末/考试类条目的开放时间可能尚未开始，或需要监考。先读列表上的开放时间；未开放或不允许自动化的考试不要尝试。

## 2. 单题作答流程

对每个待做题目重复：

1. **截图并读题**：
   ```powershell
   python scripts/adb_ui.py shot work/q.png
   powershell -NoProfile -ExecutionPolicy Bypass -File scripts/ocr.ps1 -Path work/q.png
   ```
   并用图像查看能力确认题干、题号、题型（单选/多选/判断）和每个选项的完整文字。不要只相信 OCR：选项顺序、判断题的“对/错”、多行选项都可能被 OCR 错读或漏读。
   - 第一次进入时可能先出现“温馨提示/确认”弹窗，按屏幕文字点击后再读题。
   - 选项顺序是随机的；**按选项内容答题，不能按 A/B/C/D 或旧截图的位置背答案**。
2. **判断答案**：使用课程教材、课件和可信资料；不确定时查证。不要为了猜测而随便选。答题口径见 `references/answer-policy.md`。
3. **定位选项**：
   - 多数情况下可直接看截图；`find_options.py` 用一条扫描线找选项卡片的中心：
     ```powershell
     python scripts/find_options.py work/q.png
     ```
     输出类似 `A: top=... bottom=... center=...`。先核对它找到的每一行对应哪段文字，再点中心。
   - 如果题型或选项排布不同，不要把脚本输出当真理；用截图/OCR/无障碍树重新确认。
4. **点选**：
   ```powershell
   python scripts/adb_ui.py tap 540 690
   ```
   多选题逐项点击，项与项之间留出 0.4 秒以上；点击后等 1.5–3 秒再继续。不要连点同一位置。
5. **确认选中**：立刻截图，看选中的圆圈/高亮。如果看不清，可用 Pillow 对选项中心左侧的标记区域取色核对；选中标记通常是绿色（实测约为 RGB `3,195,125`，不同主题可能不同）：
   ```powershell
   python -c "from PIL import Image; im=Image.open('work/q.png').convert('RGB'); print([(y, im.getpixel((120,y))) for y in (690,891,1092,1293)])"
   ```
   坐标只是示例；以截图实际尺寸和圆心为准。确认每个想选的项都变绿、没选的项没变绿。
6. **下一题**：用界面上的“下一题”按钮或题卡跳转；等页面加载后再截图，防止截到上一题的旧画面。

判断题：**必须看图中的“对/错”标签**。OCR 经常漏掉这两个字，选项顺序也会变化；“对”的选项可能在 A 或 B。

## 3. 交卷前的强制检查

每次交卷前都要打开“题卡”并确认：

- 所有题目都是已作答状态（例如 1–10 全部变绿/实心）。
- 题卡可能延迟或显示旧状态：如果某题明明已经选了却仍显示空白，点进该题，把答案**取消再选一次**，回到题卡确认。不要和界面争辩，用“重新点选”强制它保存。
- 如果点击“提交作业”后弹出“你还有 1 题未做”等提示，点“继续答题”，回到题卡找那道未记录的题；**不要点“提前交卷”**。
- 全部确认后再提交。提交确认弹窗通常会问“你已全部完成本次作业，确认要交卷吗？”；按屏幕文字确认。

题卡页面示例坐标见 `references/coordinates.md`。不同分辨率、字体和 App 版本可能不同，先用截图定位。

## 4. 交卷后核对与重做

1. 提交后回到作业列表的“已上交”标签，找到对应章节，确认状态为“已批阅”并读取分数。
2. 若用户要求补到满分或仍有“未上交”的可用作业：
   - 进入该作业的已批阅复习页；找“查看对错”。判断题页面通常直接有该按钮；多选/单选题可能需要在选项下方或滚动后查看。
   - 点“查看对错”后，页面会显示“回答正确/错误，得分：…”。有的题型结果在选项下方，需要向下滚动才能看到。
   - 找到错误题后，用课程知识或可信资料判断正确选项；注意复习页会重新打乱选项，仍按**内容**选。
   - 点“申请重做”，读清弹窗（例如剩余重做次数），确认后等待“申请已通过”提示；再进入作业修正错题并重新提交。
   - 重做页面有时会保留旧答案，但**选项顺序重新随机**，也可能出现题卡状态延迟；按第 2–3 节重新确认。
   - 每次重做后都要查分确认。不要为了刷满分无限消耗次数；按用户目标决定停止。
3. 如果平台判分与教材答案有冲突，以平台实际判分为准；记录问题，不要把冲突答案当成永久事实。个别题库的选项池/选项措辞可能不一致，重做时也可能换一组选项；仍按当前屏幕上的内容判断。
4. 若最终作业已经全部提交，向用户报告：哪些章节完成、分数各是多少、还有什么“未上交”、未开放考试的时间。不要把截图、账号信息上传到任何仓库。

## 5. 网络、登录与异常处理

- **页面显示“网络状态不佳/请切换网络”**：
  1. 点页面上的“重新加载”，等待 5–10 秒。
  2. 仍然失败时，先让 App **大退重进**：`am force-stop com.able.wisdomtree`，再启动（`python scripts/adb_ui.py startapp com.able.wisdomtree`），等待加载。
  3. 大退后如果进入登录页，**不要索要或代填密码/验证码**。有时稍等会自动恢复；如果仍停在登录页，请用户手动登录。
  4. 如果重进后仍提示网络不佳，停止并请用户确认网络。除非用户明确要求，不要更换手机/电脑网络、修改代理、热点或其他系统网络设置。
- **图形验证/安全验证**：出现验证码弹窗时停止自动操作，请用户完成；验证通过后先截图确认页面状态，再继续。不要尝试破解或重复提交。
- **页面空白、UI 树稀疏、截图是旧页面**：等 2–5 秒再截图；H5/WebView 常常读不到无障碍树，因此视觉读取优先。仍不行时退出重进。
- **点选不生效/题卡显示空白**：见第 3 节；点进该题，切换另一个选项再切回原答案，等 2–3 秒，回题卡确认。
- **ADB 报错**：检查 `adb start-server`、手机解锁、USB 调试授权、数据线；`devices` 中有多台设备时设置 `ANDROID_SERIAL`。
- **当前手机屏幕解锁或 App 在前台**：不要在锁屏或系统弹窗上继续点击；先处理或请用户处理。

更详细的故障树见 `references/diagnostics.md`。

## 6. 答案与内容口径

- 以课程教材、课件、官方公开资料为准；不要凭空编造。
- 多选题必须选全所有符合题意的项；单选/判断题只选一个。选项顺序随机，必须逐字核对内容。
- 判断题要特别检查否定词、时间、人物、会议名称等容易“看反”的词。
- 需要查资料时只查公开信息；不要上传用户的账号、姓名、学号、截图或设备信息。
- 本技能**不内置任何课程答案或题库**；每道题由 Agent 按内容作答。

详见 `references/answer-policy.md`。

## 7. 隐私与仓库卫生

- 截图、OCR 文本、UI dump 可能含姓名、学号、课程、成绩、账号或设备信息。统一放进工作区的 `work/` 等临时目录，**不要放进技能目录或提交到 Git**。本仓库的 `.gitignore` 已忽略这些常见产物。
- 不要在命令输出中把设备序列号、账号、手机号、密码、Cookie、Token 粘贴给仓库或公共问题。
- 交付前运行一次文本扫描，检查绝对路径、设备序列号、手机号、邮箱、私有 IP、用户名、学校名、课程成绩和截图文件名。
- 本技能包的脚本不含设备序列号、账号、网络地址或本地用户名；提交作者信息也使用通用占位名。

## 8. 文件与参考

```text
.
├── SKILL.md
├── scripts/
│   ├── adb_ui.py          # ADB 设备发现、截图、点击、滑动、UI 树
│   ├── find_options.py    # 从截图定位选项卡片中心
│   ├── ocr.ps1            # Windows OCR（可选）
│   ├── ocr.cmd            # PowerShell 包装
│   └── requirements.txt
└── references/
    ├── workflow.md        # 扩展操作手册与决策表
    ├── diagnostics.md     # 故障树与恢复流程
    ├── coordinates.md     # 1080×1920 参考布局与校准方法
    └── answer-policy.md   # 作答、复核与重做口径
```

### 脚本速查

| 目的 | 命令 |
|---|---|
| 列出设备 | `python scripts/adb_ui.py devices` |
| 截图 | `python scripts/adb_ui.py shot work/q.png` |
| Windows OCR | `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/ocr.ps1 -Path work/q.png` |
| 找选项中心 | `python scripts/find_options.py work/q.png` |
| 点击 | `python scripts/adb_ui.py tap X Y` |
| 滑动 | `python scripts/adb_ui.py swipe X1 Y1 X2 Y2 500` |
| 启动 App | `python scripts/adb_ui.py startapp com.able.wisdomtree` |
| 看前台 Activity | `python scripts/adb_ui.py focus` |
| 看 UI 树 | `python scripts/adb_ui.py ui` |
| 强制停止 App | `python scripts/adb_ui.py shell "am force-stop com.able.wisdomtree"` |
| 任意 shell | `python scripts/adb_ui.py shell "命令"` |

需要时再读：
- `references/workflow.md`：完整执行顺序与异常分支。
- `references/diagnostics.md`：常见问题与处理。
- `references/coordinates.md`：仅作参考的布局坐标和校准方法。
- `references/answer-policy.md`：如何判断、复核、改题。

> 研究、学习或个人使用请遵守所在课程与平台的规则；本技能不提供绕过监考、身份验证或安全验证的能力。
