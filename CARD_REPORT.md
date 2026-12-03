# 大厅终端浅色验收

工作分支 `codex/terminal-light-1202`，基点 `039b055`。

## 实现

`75d3b28` 修改了 `terminal.css`、`terminal.js` 和 `core-render.js`。

- 纸色用 `--paper-2`（`#e4dfd7`）做机壳，`--paper`（`#ebe7e0`）做屏幕。夜色用 `--lit-paper`（`#ece6d8`）做屏幕，以灯下纸混入 7% 的 `--lit-ink` 做机壳（约 `#ded8cb`）。夜色终端局部映射 `--ink`、`--ink-2`、`--ink-3` 和 `--copper` 到对应的 `--lit-*`，并用 22% 的灯下墨色做 `--rule`。
- PowerShell 提示符用深蓝 `#012456`，bash 提示符用深绿 `#235831`，保留原来的字重差异。正文和输入光标用 `--ink`。细滚动条用 75% 的 `--ink-3` 混合 25% 的 `--ink-2`。圆角沿用 `var(--radius)`。
- 两种 shell 共用新增的 `PALETTE.light`。白和亮白随主题映射为正文墨色。SGR 2 用 `--ink-2` 表示减弱，有指定前景色时混入 30% 的 `--ink-2`。24 位 SGR 文字颜色保留 25% 的原色并混入 75% 的正文墨色。进度的旋转符、扫光、彩条和闪烁数字从 OKLCH 明度 `0.46` 起算，原有扫光分档为 `0`、`0.05`、`0.10`。
- 旧屏幕保留三条浅墨划痕（5%、4%、3%）、2% 的扫描线和最深 5% 的暗角，移除彩色竖线和文字发光。
- `terminal.css` 局部覆写 `--shadow-terminal`，保留 `0 24px 60px` 的方向和范围。纸色取页面纸影的 `rgb(40 30 15 / .16)`，夜色取 `rgb(0 0 0 / .4)`，机壳和屏幕的分界用细线。共享的 `kit/style-tokens.css` 包含原始定义。

## 对比度

采用 WCAG sRGB 相对亮度公式，屏幕色取自 Chrome 的计算样式。每格为「关闭质感 / 打开质感时的保守下限」，单位为比 1。打开质感的下限用 0% 到 17.64% 的墨色叠加估算，17.64% 对应五层纹理都达到最高不透明度并叠在一起。

| 前景 | 纸色前景 | 纸色对比度 | 夜色前景 | 夜色对比度 |
| --- | --- | ---: | --- | ---: |
| 正文、回显和光标 | `#1d1b18` | 13.94 / 9.78 | `#22231f` | 12.71 / 9.04 |
| PowerShell 提示符 | `#012456` | 12.28 / 8.90 | `#012456` | 12.16 / 8.81 |
| bash 提示符 | `#235831` | 6.78 / 5.50 | `#235831` | 6.72 / 5.42 |
| dim | `#5d5850` | 5.72 / 4.76 | `#55554c` | 6.05 / 4.94 |
| warn | `#75500e` | 5.86 / 4.86 | `#75500e` | 5.80 / 4.79 |
| error | `#89232b` | 7.28 / 5.91 | `#89232b` | 7.22 / 5.85 |
| ok | `#235831` | 6.78 / 5.50 | `#235831` | 6.72 / 5.42 |
| 30 黑 | `#1d1b18` | 13.94 / 9.78 | `#22231f` | 12.71 / 9.04 |
| 31 红 | `#89232b` | 7.28 / 5.91 | `#89232b` | 7.22 / 5.85 |
| 32 绿 | `#235831` | 6.78 / 5.50 | `#235831` | 6.72 / 5.42 |
| 33 黄 | `#684b14` | 6.54 / 5.33 | `#684b14` | 6.48 / 5.25 |
| 34 蓝 | `#203f79` | 8.32 / 6.51 | `#203f79` | 8.24 / 6.41 |
| 35 品红 | `#663376` | 7.41 / 5.92 | `#663376` | 7.34 / 5.85 |
| 36 青 | `#07535c` | 7.10 / 5.73 | `#07535c` | 7.03 / 5.64 |
| 37 白 | `#1d1b18` | 13.94 / 9.78 | `#22231f` | 12.71 / 9.04 |
| 90 亮黑 | `#5d5850` | 5.72 / 4.76 | `#55554c` | 6.05 / 4.94 |
| 91 亮红 | `#a4313c` | 5.53 / 4.69 | `#a4313c` | 5.47 / 4.64 |
| 92 亮绿 | `#2b6339` | 5.78 / 4.82 | `#2b6339` | 5.73 / 4.74 |
| 93 亮黄 | `#75500e` | 5.86 / 4.86 | `#75500e` | 5.80 / 4.79 |
| 94 亮蓝 | `#2d5191` | 6.32 / 5.20 | `#2d5191` | 6.26 / 5.12 |
| 95 亮品红 | `#823785` | 6.01 / 5.00 | `#823785` | 5.95 / 4.94 |
| 96 亮青 | `#09626e` | 5.71 / 4.79 | `#09626e` | 5.66 / 4.72 |
| 97 亮白 | `#1d1b18` | 13.94 / 9.78 | `#22231f` | 12.71 / 9.04 |
| 24 位 DVD 紫样例 | `#4c364a` | 8.79 / 6.77 | `#503c4f` | 8.02 / 6.24 |
| 24 位颜色的最亮输入（白） | ≈ `#565452` | 6.13 / 5.04 | ≈ `#595a57` | 5.57 / 4.62 |
| 滚动条滑块 | ≈ `#7f7970` | 3.50 / 3.13 | ≈ `#717065` | 4.01 / 3.49 |

彩虹逐一检查了 48 个色相和 3 个扫光明度，共 144 种颜色。下表给出每个明度中对比度最低的颜色。

| OKLCH 明度 | 最低对比度的颜色 | 纸色对比度 | 夜色对比度 |
| --- | --- | ---: | ---: |
| 0.46 | `#006d63` | 5.06 / 4.33 | 5.01 / 4.27 |
| 0.51 | `#00796f` | 4.30 / 3.77 | 4.26 / 3.71 |
| 0.56 | `#3c8566` | 3.60 / 3.21 | 3.56 / 3.16 |

## 地板日志回归

比对脚本从 `039b055` 读取基点的渲染模块，用当前工作区的同一份 `floor-log.js` 分别跑两个版本。固定时钟后，比较动画开、关各五帧的真实 DOM 序列化输出，并比较默认 Tango 及旧 Campbell 调色的 SGR 前景、索引色、真彩、粗体、dim、重置与 100% 完成色。两份 UTF-8 序列化结果均为 50,934 字节，逐字节相同，SHA-256 为 `cdbb5033d17cf2c1ffbab07dc3b004b1fc75d8cccf286c5fafe8fd5412029f2a`。

[复现脚本](C:/dp-rel/tmp/terminal-light-1202/check-terminal.mjs) · [基点输出](C:/dp-rel/tmp/terminal-light-1202/floor-before.json) · [当前输出](C:/dp-rel/tmp/terminal-light-1202/floor-after.json) · [测量数据](C:/dp-rel/tmp/terminal-light-1202/verification.json)

## 搜索和测试

- 在 `tests/` 用 `rg --glob-case-insensitive --glob '!*b[l]ind*' -il 'terminal|term-|core-render|PALETTE|012456' -- tests` 搜索，共 27 个文件命中。终端及输出相关的命中为 `test_ime_activity.mjs`、`test_geo_progress.mjs`、`test_webui.py`、`test_geo_speed.py` 和 `test_info_dl.py`。其余为编辑器、色表、光学材料或打包文件中的同名词。
- 追加搜索 `terminal.css`、`terminal.js`、`core-render.js`、`style-tokens.css`、`progressLine`、`painted(`、`floor-log.js`、`openTerminal` 和 `function key(e)`。命中终端核心渲染与 IME 两个已有测试。另有传真、预设测试引用共享样式，以及编辑器基准脚本中的同名 `painted`。在 `troubleshoot.json` 查了四个可能改动的文件名，无行号引用。
- `node tests/test_geo_progress.mjs` 通过。进度事件能限制到 0%–100%，已有视图复用和倒计时检查通过。
- `node tests/test_ime_activity.mjs` 通过。42 次键盘事件覆盖 14 个实际入口，审查了 15 处原始 Enter 判断。显式指定卡片允许的 `chrome-headless-shell`，关闭 GPU。
- 开发中的 4 项终端后端检查通过。交卡前运行下列相关 Python 测试一次，55 项通过，另有 3 项子测试通过。

```powershell
python -X utf8 -B -m pytest -n 2 '--ignore-glob=*b[l]ind*' --basetemp='C:/dp-rel/tmp/terminal-light-1202/pytest-final' -o cache_dir='C:/dp-rel/tmp/terminal-light-1202/pytest-cache' -q tests/test_webui.py tests/test_geo_speed.py tests/test_info_dl.py -k 'terminal or job_log_comes_from or state_takes_the_disc_type_per_request or page_scripts_are_typed_javascript or test_geo_speed or test_info_dl'
```

- 运行一次 `python -X utf8 -B -m discprobe selftest`，设 `TEMP`、`TMP` 和 `DISCPROBE_TEST_TMP` 到卡片目录，并用 `PYTHONPATH` 加载临时的路径过滤。日志有 1,517 条 `ok`。退出码为 1，唯一失败的检查组是 `test_focal_geometry`。该组的 `test_flash_vector_turn_and_custom_ruler` 与 `test_frozen_photo_and_video_placement_geometry` 依赖受限路径，过滤层拦截了访问。自检中由既有编辑器测试写到工作区的临时报告已移入卡片临时目录。

[自检日志](C:/dp-rel/tmp/terminal-light-1202/selftest.log) · [路径过滤脚本](C:/dp-rel/tmp/terminal-light-1202/selftest-guard/sitecustomize.py)

## 截图

在工作区运行 `node C:/dp-rel/tmp/terminal-light-1202/check-terminal.mjs`，用 `DP_TEST_BROWSER` 明确指定卡片允许的无头浏览器。基点和当前实现各 8 张，覆盖纸色、夜色、PowerShell、bash 与旧屏幕质感开关，均为 1440 × 900、像素比 1。截图从真实大厅点击终端入口，输入 `help`，由本地替身接口提供 16 色、24 位色和 67% 的进度。截图关闭动效以固定对照帧。逐组断言标题、输出文本，以及面板、标题栏、屏幕、输入框的坐标和尺寸与基点一致。

[并排复查页](C:/dp-rel/tmp/terminal-light-1202/shot-review.html) · [基点截图](C:/dp-rel/tmp/terminal-light-1202/shots/before/) · [当前截图](C:/dp-rel/tmp/terminal-light-1202/shots/after/)

## 范围

使用模拟盘和替身数据，实盘和完整盘镜像未测。浏览器验收使用了指定的本机无头浏览器。截图之外的屏幕尺寸未单独截图。开工和大测试前均检查 C、D 两盘，最低约为 15.04 GiB 和 106.19 GiB。没有需要用户决定的问题。

## 审卡补改（网页会话）

24 位颜色原来一律 `color-mix(… 25%, var(--ink))`，等于压成 75% 墨色，核心的紫色强调、图片预览（`imagecheck.py`、`banner.py` 的半块字符）都变成近灰。改成 `onPaper()`：已经够深的颜色原样保留；不够的在线性光里三通道同比例压暗，色相不变，只压到对两种纸（`#ebe7e0`、灯下纸 `#ece6d8`）中较暗那张 5.4:1。目标定 5.4 而不是 4.5，是因为复跑 `check-terminal.mjs` 时发现打开旧屏幕质感后叠层会把 4.6:1 的颜色拉到 3.97:1。4000 个随机颜色最低 5.45:1。复跑 `check-terminal.mjs`（16 张截图、地板日志 50,934 字节逐字节相同、对比度检查）、`test_geo_progress.mjs`、`test_ime_activity.mjs` 都通过。

STATUS: DONE
