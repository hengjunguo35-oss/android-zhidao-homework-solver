# Android Zhidao Homework Solver Skill

一个面向 AI Agent 的 Android 自动化技能：通过 USB ADB 操作“知到/智慧树”App，在用户授权的课程里完成**作业、章节测试和单元测试**，并支持查分、查看对错和重做错题。它不绑定特定手机型号、账号、网络或课程。

技能把完整流程写成 Agent 可以直接执行的指令，并提供可运行的脚本：

- 设备发现、截图、点击、滑动、UI 树、启动 App；
- 截图 OCR（Windows 可选）、选项卡片定位；
- 进入课程 → 作业列表 → 读题 → 选项定位 → 点选验证 → 题卡核对 → 交卷；
- 交卷后查分、查看对错、申请重做、修正后重新提交；
- 网络异常、登录、验证码、界面状态不同步等情况的处理边界。

## 仓库内容

| 路径 | 说明 |
|---|---|
| [`android-zhidao-homework-solver/`](./android-zhidao-homework-solver/) | Skill 源代码，可直接复制到 Agent 的 skills 目录 |
| [`android-zhidao-homework-solver-skill.zip`](./android-zhidao-homework-solver-skill.zip) | 同目录打包好的技能包（解压后得到 `android-zhidao-homework-solver/`） |
| [`PRIVACY-CHECK.md`](./PRIVACY-CHECK.md) | 本项目打包后的隐私与脱敏检查记录 |

## 环境要求

- 安卓手机，已开启“开发者选项”和“USB 调试”，并在电脑上授权调试；
- 电脑已安装 ADB，`adb start-server` 可以正常连接手机；
- Python 3.9+；
- 使用 `scripts/find_options.py` 时安装 Pillow：
  ```powershell
  python -m pip install -r android-zhidao-homework-solver/scripts/requirements.txt
  ```
- Agent 能查看截图。没有视觉能力时，需要用户提供题目文字；Windows OCR 仅为可选辅助；
- `scripts/ocr.ps1` 仅在 Windows 10/11 上可用（使用系统 OCR 语言包）；其他系统可直接使用 ADB 脚本并依赖 Agent 的图像理解。

## 安装到 DeepSeek Harness

将技能文件夹复制到工作区的 `.dsh/skills/` 下，重新加载技能：

```powershell
Copy-Item -Recurse .\android-zhidao-homework-solver "<你的工作区>\.dsh\skills\"
```

然后在会话中加载 `android-zhidao-homework-solver`。也可以直接解压 zip 得到同名文件夹。

## 在其他 Agent 或终端中使用

不需要 DSH；让 Agent 阅读 [`SKILL.md`](./android-zhidao-homework-solver/SKILL.md) 和它指向的参考文档，然后按里面的命令执行即可。核心命令：

```powershell
cd .\android-zhidao-homework-solver

python scripts/adb_ui.py devices
python scripts/adb_ui.py shot work/current.png
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/ocr.ps1 -Path work/current.png
python scripts/find_options.py work/current.png
python scripts/adb_ui.py tap 540 1000
python scripts/adb_ui.py startapp com.able.wisdomtree
```

先创建一个独立的 `work/` 目录保存截图。截图可能包含姓名、学号、课程、成绩等信息，**不要把它们放进技能目录或提交到 Git**。

## 执行边界

- 只操作当前用户指定、且已授权的账号和课程；不要碰其他课程。
- 不代填登录密码、短信验证码、支付、身份核验或图形验证码；需要时请用户处理。
- 不绕过监考、切屏检测、防作弊机制或课程规则；本技能面向用户有权使用的日常作业场景。
- 作业数量、题型、选项顺序和平台判分口径都可能变化；按当前屏幕内容作答，不依赖旧截图和固定字母。
- 本仓库**不包含任何课程答案、题库、账号、成绩或用户截图**。题目由 Agent 使用课程材料/可信资料判断。

## 隐私

- 本技能包的源文件中不包含设备序列号、手机号、邮箱、学校名、账号、网络地址、本地用户名或本地绝对路径。
- 脚本在运行时从 ADB 设备列表自动选择唯一可用设备，或使用 `ANDROID_SERIAL` / `--serial` 指定；不包含硬编码设备标识。
- 截图、OCR 文本、UI dump、日志等运行产物默认写入工作目录，并已被 `.gitignore` 忽略。
- 如发现任何个人信息，请在公开分享前删除，不要提交到仓库。

## 已知限制

- 界面是 H5/WebView 时，无障碍树经常为空，必须依赖截图/视觉。
- 不同分辨率、字体、主题、App 版本的坐标不同；`references/coordinates.md` 里的坐标只是 1080×1920 的参考。
- 填空题、作文题、附件题、需要上传文件的题，本流程没有专门支持；请根据实际页面处理或交给用户。
- 未开放的考试、需要监考或特殊权限的考试不自动作答。
- 个别题库可能存在选项池/判分口径异常；以平台实际结果和用户目标为准，避免无限重做。

## 验证

```powershell
python -m py_compile android-zhidao-homework-solver/scripts/adb_ui.py
python -m py_compile android-zhidao-homework-solver/scripts/find_options.py
python android-zhidao-homework-solver/scripts/adb_ui.py --help
```

在连接手机并启动 ADB 服务后，可运行 `devices`、`shot`、`find_options.py` 和 OCR 脚本做一次屏幕/图片链路验证。

## License

MIT；见 [`LICENSE`](./LICENSE)。
