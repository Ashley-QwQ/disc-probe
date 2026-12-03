# 卡 D · 样式变量

任务基点 `eca28c7`，工作分支 `codex/style-tokens-1202`。实现提交 `53e0969`，本报告随后的独立提交记录截图、清点和验收结果。

工作树根目录的 `CARD_REPORT.md` 在基点存放此前的社区卡报告。本卡使用指定的同一文件名，旧报告可从 `eca28c7:CARD_REPORT.md` 取得。

## 本层迁移

| 变量 | 值和使用处 |
|---|---|
| `--radius` | `2px`，次要页面的普通控件、卡片和输入区域。 |
| `--shadow-sheet` | 传真纸和首次提示共用。纸色为 `-14px 18px 40px rgb(40 30 15 / .16)`，夜色为 `-14px 18px 40px rgb(0 0 0 / .4)`。数值与旧声明相同。 |
| `--shadow-terminal` | 终端外壳原有的 `0 24px 60px rgba(0, 0, 0, .35)`，配 `0 0 0 1px rgba(255, 255, 255, .06) inset`。 |
| `--font-body`、`--font-data` | Archivo + 原系统黑体回退，与 `ui-monospace, "Cascadia Mono", Consolas, monospace`。学习页原有的 `--font`、`--mono` 改为同值别名，引导的数据字体回退引用 `--font-data`。 |
| `--font-terminal` | `"Cascadia Mono", Consolas, ui-monospace, monospace`，保留终端原来的优先顺序。 |

共享定义放在 `home/kit/style-tokens.css` 的 `:root`。主页和开发照相页经 `kit.css` 加载，学习页由 `page.css` 加载，照片标定和往期作品的独立预览直接加载。传真和预设的浏览器夹具引用同一份定义。`--font-title` 沿用 `fonts/titles.css` 已有的标题专用栈。 [共享变量](discprobe/web/home/kit/style-tokens.css) · [标题字体](discprobe/web/fonts/titles.css#L188)

| 文件 | 圆角替换数 | 其他迁移 |
|---|---:|---|
| `burn-stop.css` | 1 | |
| `curve-edit.css` | 1 | |
| `faxnews.css` | 8 | 纸色和夜色两条投影取自同一主题变量。 |
| `guide.css` | 3 | 引导的数据字体改用共享回退。 |
| `photocal.css` | 14 | |
| `presetio.css` | 5 | |
| `shelf.css` | 2 | |
| `terminal.css` | 4 | 外壳投影和终端字号简写引用变量。 |
| `pastworks.css` | 8 | |
| `learn/page.css` | 2 | 学习页的正文和数据字体栈取自共享定义。 |

共 48 处，46 处收至 2px、2 处已有 2px。`afterburn.css` 的纸面投影已用 `--paper-desk`，`checkburn.css` 沿用刻录页样式，`burn-stop-tokens.css` 只包含既有危险提示色。盘面、圆形放大镜、圆点和旋钮的 50% 按原几何保留。传真开始键的按压叠层贴着烤图中的投影轮廓，约 45.6 × 39.3 的椭圆，等换图时一起核对。0 保留给全屏画布、单底线输入框和标签栏等明确要直角的状态。状态内描边、照片角标描边、预设灯的局部发光和纸张接触影仍应独立于浮层投影。

## 第二层

### 剩余页面和光向

1. 卡 A、B、C 合流后，再从当前选择器和计算样式核对 `index.html`、`footer.css`、`newplan.css`、`burn.css`、`preview.css`、`design.css`、`design/`、`lobby.css`。独立的 `phone/index.html`、`samples.html`、`ui.css`、`trial.css`、kit 组件和开发预览也在清点表中。普通控件走 2px，按用途逐个确认 0、仅部分角的裁切、圆形和应用图标。
2. 把真实投影按纸面或桌面标高归到一两种共用投影。保留既有场景投影参数 `--glass-desk`、`--glass-drive` 和 `--paper-desk` 做迁移参照。传真纸和终端的当前阴影已经抽取，方向仍分别为左下 `14:18` 和垂直下方，等视觉决定后再和 STYLE.md 的左下 `40:22` 对齐。状态边框、接触影和滤镜剪影各按用途验收。

### 深青底与烤图

| 底色位置 | 与烤图的关系 | 第二层安排 |
|---|---|---|
| 首页库架、标定与刻录机 | 首页暗色 `--paper` 已是 `#0a1114`。机器、远桌面、灯和遮罩跨 `index.html`、`calstage.js`、`caltop/`、`burn.css` 工作。`caltop/anim/anim.json` 仍有远桌面 `#10181c`。 | 烤图、元数据远桌面、CSS 补底以及设备阴影同批校准。灯下纸以 `#ece6d8`、墨字 `#22231f` 作目标。 |
| 大厅 | `lobby.css` 的 `--lb-bg` 可从场景元数据取值，缺省为 `--paper`。边缘接 `lobby/` 的夜色底图和物件。 | 先与大厅卡核定最终图层和接缝，再同步场景元数据和 CSS 缺省值。 |
| 新作品、照片标定和往期作品 | `top_dark.webp`、`desk_dark.webp`、`paper_dark.webp` 互用。往期作品 `#0f181c` 是桌面图及渐变下的补底，`.pw-hole` 是入场时的文件盒暗部。照片标定单独预览的灯下纸与字色需同场验收。 | 按桌面、纸张和文件盒分别对齐，横竖窗口检查接缝与内容边界。 |
| 传真与预设导入导出 | `.fx`、`.presetio` 的 `--paper` 贴到传真 `top_dark.webp`、预设桌的 `desk_*_dark.webp`；两页的夜色纸张和装置分层。 | 和底图对齐补底、压键叠层和灯下纸，夜色 CSS 和资源成对验收。 |
| 样式样例和工具外壳 | `tokens.css` 主底 `#0e1317`，`trial.css` 三个试验配色主底 `#121211`。`samples.html` 两者都加载，工具样件可独立核对，`tools/build_neo.py` 也会读取 `tokens.css`。 | 确认仍需保留的试验预设，再迁移通用色板并验证使用同源变量的界面。 |
| 学习页、手机页、停止刻录和刻录报告 | 学习页和手机页已经用 `#0a1114` / `#121a1e`。正文、面板和对话提示走 CSS 调色，刻录后结果面板用 `--lit-paper`，与场景接缝无关。 | 可独立复用变量，逐页查夜色字色和焦点。 |
| 终端外壳、PowerShell / bash 屏幕和 CSS 局部叠层 | `#1b1c1d`、`#012456`、`#0c0c0c` 是仿真材质和终端内容。选区、按压遮罩、渐变和按钮反白为局部层。 | 由用户决定 shell 色板是否统一，局部叠层按用途核对。 |

审查原文的 `#161d1c` 是过渡前的场景配色，基点的 CSS 和 HTML 中没有它的声明。取当前贴图四角和中心作抽样，大厅底图左上角为 `#0a1113`，新作品夜色底左上角为 `#0e1419`，预设桌夜色底左上角为 `#0c1519`，传真夜色底左上角为 `#0b1418`，夜里纸张中心为 `#e6e1d5`。远桌面覆层的四角 alpha 为 1/255，应拿合成后的桌面来验色。这说明场景已有接近深青的部分，重渲范围应以逐组接缝和亮纸复核为准。STYLE.md 的约 108 个文件是原审查估数。发布时建议在同一工作树对齐夜色 CSS 和相邻烤图，再用 1440×900 的一致构图检查接缝与灯下纸。

### 字体取舍

| 字体 | 当前用途 | 待定取舍 |
|---|---|---|
| Archivo / Archivo Title | 首页、手机、学习页、开发预览与样例。`Archivo Title` 是标题用的同源注册。 | 保留正文和标题的 Archivo；核对整字库和拉丁子集入口后，再决定是否缩减资产。 |
| Disc Title SC 与标题回退 | `fonts/titles.css` 已用同包的思源黑体 Heavy 子集注册 `Disc Title SC`，并有 `Disc Title SC Fallback` / `Disc Title Latin Fallback` 校准回退。首页、学习页、手机页和多个预览已接入。 | 保留子集和校准回退，核对界面标题字符覆盖以及用户自定标题的系统回退。 |
| Mona Sans | `trial.css` 的 `data-face="mona"`，由 `samples.html` 选择。 | 如样例仍需比较则保留；如只维护正式样式，移除选择后再评估字体文件。 |
| Smiley Sans | `trial.css` 的中文标题试验。`SmileySans-Oblique.woff2` 同时供大厅手写字体注册。 | 试验标题可收回思源子集，删除资产前检查大厅引用。 |
| LobbyHand | `lobby.css` 的 `.lb-rug-greeting`，由 Smiley Sans 全集和问候语子集分段提供。 | 由用户决定是否只保留大厅问候语的手写用法，并据此判断全集能否精简。 |
| 系统黑体与等宽回退 | 系统黑体供 CJK 正文和标题缺字，等宽栈供数据、路径、命令和终端。老样例、手机和预览仍有一些自带栈。 | 确认终端是否接受等宽顺序统一，逐处复核传真刊头等目前以等宽修饰的非数据文字。 |

需要用户定案的是大厅手写字体、样例字体开关、终端的机壳和屏幕是否纳入深青，以及两个新增阴影在下一层归入哪一档。

## 截图对照

1440×900，像素比 1，纸色和夜色各一套。Chrome Headless Shell 读取 `eca28c7` 的原样式和当前工作树的样式。独立预览和学习页用仓库页面，其余按原组件挂载，用固定输入、同一主题与减弱动效取景。表中数值是 RGB 至少一通道变化的像素数，粉色标记变化位置。所测画面不涵盖所有控件状态、窗口尺寸与真实光驱。

[并排复查图](<C:/dp-rel/tmp/style-tokens-1202/shot-review.html>) · [像素计数和坐标](<C:/dp-rel/tmp/style-tokens-1202/shot-results.json>)

| 场景 | 纸色变化 | 夜色变化 | 变化位置 |
|---|---:|---:|---|
| 停止刻录 | 66 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/stop-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/stop-light.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/stop-light.png>) | 70 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/stop-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/stop-dark.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/stop-dark.png>) | 停止面板边角及贴近圆角的边线抗锯齿。倒计时结束后固定画面。 |
| 辅助修正 | 144 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/curve-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/curve-light.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/curve-light.png>) | 144 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/curve-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/curve-dark.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/curve-dark.png>) | 三个角度输入框的四角。 |
| 传真首次提示 | 128 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/fax-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/fax-light.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/fax-light.png>) | 128 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/fax-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/fax-dark.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/fax-dark.png>) | 来源输入框和按钮的四角。纸张阴影保留原数值。 |
| 新手引导 | 240 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/guide-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/guide-light.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/guide-light.png>) | 240 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/guide-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/guide-dark.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/guide-dark.png>) | 关闭和四个播放控制的边角。 |
| 照片标定 | 2,785 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/photo-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/photo-light.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/photo-light.png>) | 3,017 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/photo-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/photo-dark.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/photo-dark.png>) | 相片区边线、添加照片、跳过和对齐按钮的四角，及圆角影响的软投影边缘。 |
| 预设导入 | 1,243 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/presetio-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/presetio-light.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/presetio-light.png>) | 1,223 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/presetio-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/presetio-dark.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/presetio-dark.png>) | 导入页虚线投放区的边线、选文件和导入按钮的四角。 |
| 盘库 | 96 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/shelf-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/shelf-light.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/shelf-light.png>) | 96 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/shelf-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/shelf-dark.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/shelf-dark.png>) | 列表边缘和改名输入框的四角。由首页搭配模拟批次数据打开。 |
| 终端 | 3,599 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/terminal-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/terminal-light.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/terminal-light.png>) | 712 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/terminal-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/terminal-dark.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/terminal-dark.png>) | 外壳、屏幕、关闭键及随外壳四角变化的软投影边缘，正文字符相同。 |
| 往期作品 | 455 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/pastworks-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/pastworks-light.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/pastworks-light.png>) | 663 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/pastworks-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/pastworks-dark.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/pastworks-dark.png>) | 固定演示时钟，使信封旋转和缩略图在两边一致，再比较作品详情按钮及印章边缘。 |
| 色彩解算审计 | 14 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-colour-solver-audit-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-colour-solver-audit-light.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/learn-colour-solver-audit-light.png>) | 14 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-colour-solver-audit-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-colour-solver-audit-dark.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/learn-colour-solver-audit-dark.png>) | 命令区角部或当前视口无差异。 |
| 第一张彩盘（英） | 0 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-first-colour-disc-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-first-colour-disc-light.png>) | 0 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-first-colour-disc-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-first-colour-disc-dark.png>) | 当前页面没有显示改动的命令块或折叠区。 |
| 第一张彩盘（中） | 0 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-first-colour-disc.zh-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-first-colour-disc.zh-light.png>) | 0 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-first-colour-disc.zh-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-first-colour-disc.zh-dark.png>) | 当前页面没有显示改动的命令块或折叠区。 |
| 光栅卡（英） | 62 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-grating-card-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-grating-card-light.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/learn-grating-card-light.png>) | 62 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-grating-card-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-grating-card-dark.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/learn-grating-card-dark.png>) | 命令块、折叠区边缘。 |
| 光栅卡（中） | 62 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-grating-card.zh-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-grating-card.zh-light.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/learn-grating-card.zh-light.png>) | 62 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-grating-card.zh-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-grating-card.zh-dark.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/learn-grating-card.zh-dark.png>) | 命令块、折叠区边缘。 |
| 盘上图像原理（英） | 72 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-how-disc-images-work-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-how-disc-images-work-light.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/learn-how-disc-images-work-light.png>) | 72 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-how-disc-images-work-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-how-disc-images-work-dark.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/learn-how-disc-images-work-dark.png>) | 折叠区边缘。 |
| 盘上图像原理（中） | 96 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-how-disc-images-work.zh-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-how-disc-images-work.zh-light.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/learn-how-disc-images-work.zh-light.png>) | 96 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-how-disc-images-work.zh-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-how-disc-images-work.zh-dark.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/learn-how-disc-images-work.zh-dark.png>) | 折叠区边缘。 |
| 为什么要标定（英） | 48 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-why-calibrate-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-why-calibrate-light.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/learn-why-calibrate-light.png>) | 48 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-why-calibrate-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-why-calibrate-dark.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/learn-why-calibrate-dark.png>) | 折叠区边缘。 |
| 为什么要标定（中） | 48 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-why-calibrate.zh-light.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-why-calibrate.zh-light.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/learn-why-calibrate.zh-light.png>) | 48 px · [前](<C:/dp-rel/tmp/style-tokens-1202/shots/before/learn-why-calibrate.zh-dark.png>) / [后](<C:/dp-rel/tmp/style-tokens-1202/shots/after/learn-why-calibrate.zh-dark.png>) / [差异](<C:/dp-rel/tmp/style-tokens-1202/shots/diff/learn-why-calibrate.zh-dark.png>) | 折叠区边缘。 |

## 验收

按 WEB-CARD-RULES 查 `tests/` 的样式文件名、预览页路径、学习页路径和本次修改的选择器。命中项与补充覆盖均见下表。`tests/data/troubleshoot_queries.jsonl` 是查询数据，由 `test_troubleshoot.py` 验证。JS 接口、页面文案和已有故障字典引用行号没有变化。

检索的类名和 ID 为 batch-rename、burn-stop、curve-controls、fx-ad-new、fx-btn、fx-halftone、fx-key、fx-notice、fx-ordered、fx-paper、fx-parcel、fx-src、fx-stamp、pc-address、pc-button、pc-disc-id、pc-float、pc-loupe、pc-message、pc-paper、pc-photo-name、pc-qr、pc-radius-editor、pc-shortcuts、pc-stamp、pc-thumb、pc-viewport、presetio、presetio-close、presetio-drop、presetio-fields、presetio-pick、presetio-title、pw-act、pw-cell、pw-drop、pw-fail、pw-glass、pw-import、pw-stamp、pw-status、set-guide、set-row、sg-btn、sg-data、sg-search、shelf-list、term-bezel、term-close、term-fx、term-screen。另查了 `.fx-key.start.down` 组合、`pre` / `details` 所在学习页路径和 `kit.css`、`style-tokens.css` 等 CSS 引用。

`rg -n --pcre2 --glob '!*b[l]ind*' --iglob '!*b[l]ind*' -o -f C:/dp-rel/tmp/style-tokens-1202/grep-patterns.txt -- tests`。补充的大小写不敏感规则覆盖 Windows 路径。 [检索表达式](<C:/dp-rel/tmp/style-tokens-1202/grep-patterns.txt>)

浏览器测试队列逐个运行并显式选用 `D:/studio/kit/browsers/` 的 `chrome-headless-shell`。光驱流程用 Disc Lab 或模拟接口。TEMP、TMP、pytest basetemp、浏览器配置和日志都在本卡临时目录。Python 验收进程使用临时路径过滤器以跳过卡上排除的路径，selftest 的本地测试发现也受此过滤。每次开测前检查 C、D 两盘余量。

| 验收命令 | 结果 |
|---|---|
| `python -X utf8 -B -m pytest -n 2 -p no:cacheprovider --basetemp C:\dp-rel\tmp\style-tokens-1202\pytest "--ignore-glob=*b[l]ind*" tests/test_gui_handshake.py tests/test_afterburn.py tests/test_checkburn.py tests/test_curve_edit.py tests/test_troubleshoot.py` | 通过，65 passed · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/pytest.txt>) |
| `node tests/test_curve_edit_browser.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/curve_edit_browser.txt>) |
| `node tests/test_faxnews_browser.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/faxnews_browser.txt>) |
| `node tests/test_presetio_browser.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/presetio_browser.txt>) |
| `node tests/test_shelf_nav_browser.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/shelf_nav_browser.txt>) |
| `node tests/test_walk2_preview_browser.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/walk2_preview_browser.txt>) |
| `node tests/test_pastworks_browser.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/pastworks_browser.txt>) |
| `node tests/test_photo_wire_browser.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/photo_wire_browser.txt>) |
| `node tests/test_motion_browser.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/motion_browser.txt>) |
| `node tests/test_flow_navigation_browser.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/flow_navigation_browser.txt>) |
| `node tests/test_burn_cancel_browser.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/burn_cancel_browser.txt>) |
| `node tests/test_afterburn_browser.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/afterburn_browser.txt>) |
| `node tests/test_cd_target_browser.mjs` | 中途停止 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/cd_target_browser.txt>) |
| `node tests/test_reshoot_browser.mjs` | 未运行，夹具会生成整盘镜像 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/reshoot_browser.txt>) |
| `node tests/test_editor_texlib_browser.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/editor_texlib_browser.txt>) |
| `node tests/test_kit_browser.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/kit_browser.txt>) |
| `node tests/test_phone_page_browser.mjs` | 退出 1 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/phone_page_browser.txt>) |
| `node tests/test_rw_discs_browser.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/rw_discs_browser.txt>) |
| `node tests/test_web_errors_browser.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/web_errors_browser.txt>) |
| `node tests/test_burn_cancel.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/burn_cancel.txt>) |
| `node tests/test_photo_wire.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/photo_wire.txt>) |
| `node tests/test_presetio.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/presetio.txt>) |
| `node tests/test_review_library_newwork.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/review_library_newwork.txt>) |
| `node tests/test_rw_discs.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/rw_discs.txt>) |
| `node tests/test_rwb_flow.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/rwb_flow.txt>) |
| `node tests/test_start_guide.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/start_guide.txt>) |
| `node tests/test_faxnews_data.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/faxnews_data.txt>) |
| `node tests/test_photocal.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/photocal.txt>) |
| `node tests/test_pastworks.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/pastworks.txt>) |
| `node tests/test_pastworks_works.mjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/pastworks_works.txt>) |
| `node tests/test_burn_page.cjs` | 通过 · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/burn_page.txt>) |
| `python -X utf8 -B -m discprobe selftest` | 退出 1，1 check(s) failed · [日志](<C:/dp-rel/tmp/style-tokens-1202/test-logs/selftest.txt>) |

有 3 项补充重跑，表内采用末次结果。

CD 标靶浏览器用例前置会生成整盘测量镜像。我漏查了这一步。发现约 722 MB 的虚拟测量镜像后，停止了测试进程树。命令执行的自动审查拒绝了删除操作，文件仍在本卡临时目录 `cd-target-browser-WG2DAF/lab/iso/cd-measurement-1796257811401.iso`。补拍用例包含整盘镜像生成步骤，本次未运行。照片标定页面另有独立截图、照片流程与盘库浏览器测试覆盖。

停止刻录的首轮用例完成了 28 条检查，包含窄屏控件、双主题计时、取消以及 576 扇区测试盘的页面恢复提示。随后本机 Disc Lab HTTP 连接关闭，未跑完余下检查。使用单独的临时状态目录重跑后，32 条检查通过。刻录后浏览器用例首轮在请求本机模拟光驱速度时出现 `Failed to fetch`，隔离重跑后 24 条检查通过。 [停止刻录首轮](<C:/dp-rel/tmp/style-tokens-1202/test-logs/burn_cancel_browser-first.txt>) · [刻录后首轮](<C:/dp-rel/tmp/style-tokens-1202/test-logs/afterburn_browser-first.txt>)

手机页集成用例首轮已把三张合成照片交给桌面页，等待读取结果超过 120 秒。隔离重跑收到了三张结果，服务端撤销链接后返回了 403，但已打开的手机页仍显示连接，等待撤销提示超时。照片流程浏览器用例和照片标定独立预览均已完成。 [手机页首轮](<C:/dp-rel/tmp/style-tokens-1202/test-logs/phone_page_browser-first.txt>)

安排截图复拍时漏识别了 `test_review_library_newwork.mjs` 也在启动浏览器，两项短暂重叠。表中往期作品和学习页补拍采用随后单独运行的版本。该集成用例按自身默认路径把截图写入工作树，我已将其生成的目录移到本卡临时目录。 [盘库集成截图](<C:/dp-rel/tmp/style-tokens-1202/library-review-shots>)

`selftest` 输出 1,517 条通过记录，汇总为 1 项失败。`test_focal_geometry` 中有两个子检查请求了路径规则排除的文件，临时过滤器在读取前拦下。命令行双语帮助检查通过。编辑器子检查按默认路径生成的验收文件已移入本卡临时目录。逐文件比对了已改源码中的中文字符序列和连续问号数量。 [编辑器验收文件](<C:/dp-rel/tmp/style-tokens-1202/selftest-editor-evidence/round4/render-parity.json>)

## 全量清点

以 `eca28c7` 为准，读取 27 份 CSS 和 18 份 HTML，逐条解析 CSS 声明，含 `<style>` 和元素 `style`。深底统计亮度低的背景值和被背景引用的定义，亦列出黑色叠层以免把它们当成主底。字体统计字体族、字体栈和 `font` 简写。阴影统计盒阴影、文字阴影、滤镜投影和相关变量。同一行可能有多个声明，文件位置为改前行号。据此实点 圆角 207 条，字体 240 条，阴影 108 条，深底 96 条。

| 项目 | 文件与行 | 选择器 | 当前值 | 建议值或处置 |
|---|---|---|---|---|
| 字体 | [fonts/titles.css:11](discprobe/web/fonts/titles.css#L11) | `@font-face` | `font-family: "Archivo Title"` | 字形注册；按字体取舍表复核 |
| 字体 | [fonts/titles.css:23](discprobe/web/fonts/titles.css#L23) | `@font-face` | `font-family: "Disc Title SC"` | 字形注册；按字体取舍表复核 |
| 字体 | [fonts/titles.css:34](discprobe/web/fonts/titles.css#L34) | `@font-face` | `font-family: "Disc Title Latin Fallback"` | 字形注册；按字体取舍表复核 |
| 字体 | [fonts/titles.css:47](discprobe/web/fonts/titles.css#L47) | `@font-face` | `font-family: "Disc Title Latin Fallback"` | 字形注册；按字体取舍表复核 |
| 字体 | [fonts/titles.css:60](discprobe/web/fonts/titles.css#L60) | `@font-face` | `font-family: "Disc Title Latin Fallback"` | 字形注册；按字体取舍表复核 |
| 字体 | [fonts/titles.css:73](discprobe/web/fonts/titles.css#L73) | `@font-face` | `font-family: "Disc Title Latin Fallback"` | 字形注册；按字体取舍表复核 |
| 字体 | [fonts/titles.css:86](discprobe/web/fonts/titles.css#L86) | `@font-face` | `font-family: "Disc Title Latin Fallback"` | 字形注册；按字体取舍表复核 |
| 字体 | [fonts/titles.css:99](discprobe/web/fonts/titles.css#L99) | `@font-face` | `font-family: "Disc Title Latin Fallback"` | 字形注册；按字体取舍表复核 |
| 字体 | [fonts/titles.css:112](discprobe/web/fonts/titles.css#L112) | `@font-face` | `font-family: "Disc Title Latin Fallback"` | 字形注册；按字体取舍表复核 |
| 字体 | [fonts/titles.css:125](discprobe/web/fonts/titles.css#L125) | `@font-face` | `font-family: "Disc Title Latin Fallback"` | 字形注册；按字体取舍表复核 |
| 字体 | [fonts/titles.css:138](discprobe/web/fonts/titles.css#L138) | `@font-face` | `font-family: "Disc Title Latin Fallback"` | 字形注册；按字体取舍表复核 |
| 字体 | [fonts/titles.css:151](discprobe/web/fonts/titles.css#L151) | `@font-face` | `font-family: "Disc Title Latin Fallback"` | 字形注册；按字体取舍表复核 |
| 字体 | [fonts/titles.css:164](discprobe/web/fonts/titles.css#L164) | `@font-face` | `font-family: "Disc Title Latin Fallback"` | 字形注册；按字体取舍表复核 |
| 字体 | [fonts/titles.css:177](discprobe/web/fonts/titles.css#L177) | `@font-face` | `font-family: "Disc Title SC Fallback"` | 字形注册；按字体取舍表复核 |
| 字体 | [fonts/titles.css:189](discprobe/web/fonts/titles.css#L189) | `:root` | `--font-title: "Archivo Title", "Disc Title SC", "Disc Title Latin Fallback", "Disc Title SC Fallback", "Microsoft YaHei UI", "PingFang SC", system-ui, sans-serif` | 沿用 `--font-title`（标题专用） |
| 字体 | [fonts/titles.css:196](discprobe/web/fonts/titles.css#L196) | `h1, h2, h3, h4, .wordmark, .mark, .name, .gallery .word, .floor-log .fl-title, .lb-label, .np-title, .np-face-text, .pw-d-name, .pw-name-edit, .pw-code, .pc-wordmark, .ws-title b, .fx-print > b, .fx-sect, #hello` | `--font: var(--font-title)` | 沿用 `--font-title`（标题专用） |
| 字体 | [fonts/titles.css:197](discprobe/web/fonts/titles.css#L197) | `h1, h2, h3, h4, .wordmark, .mark, .name, .gallery .word, .floor-log .fl-title, .lb-label, .np-title, .np-face-text, .pw-d-name, .pw-name-edit, .pw-code, .pc-wordmark, .ws-title b, .fx-print > b, .fx-sect, #hello` | `font-family: var(--font-title)` | 沿用 `--font-title`（标题专用） |
| 阴影 | [home/afterburn.css:10](discprobe/web/home/afterburn.css#L10) | `.ab-sheet` | `box-shadow: var(--paper-desk)` | 沿用场景投影变量，随烤图联合核对 |
| 圆角 | [home/burn-stop.css:1](discprobe/web/home/burn-stop.css#L1) | `.burn-stop` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/burn-stop.css:10](discprobe/web/home/burn-stop.css#L10) | `.burn-stop-count` | `font: 800 28px/1 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 阴影 | [home/burn.css:9](discprobe/web/home/burn.css#L9) | `:root[data-mode="burn"] .layer.burner :is(.body,.slot-shadow)` | `filter: drop-shadow(calc(-40 * var(--drive-mm)) calc(22 * var(--drive-mm)) calc(3.5 * var(--drive-mm)) var(--glass-ink))` | 沿用场景投影变量，随烤图联合核对 |
| 字体 | [home/burn.css:27](discprobe/web/home/burn.css#L27) | `.burn-data` | `font-family: var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/burn.css:29](discprobe/web/home/burn.css#L29) | `.burn-speed select` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/burn.css:29](discprobe/web/home/burn.css#L29) | `.burn-speed select` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/burn.css:44](discprobe/web/home/burn.css#L44) | `.burn-page button,.burn-mini` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/burn.css:44](discprobe/web/home/burn.css#L44) | `.burn-page button,.burn-mini` | `font: inherit` | 保留继承或重置 |
| 字体 | [home/burn.css:56](discprobe/web/home/burn.css#L56) | `.burn-path` | `font-family: var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/burn.css:69](discprobe/web/home/burn.css#L69) | `.burn-face` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [home/burn.css:70](discprobe/web/home/burn.css#L70) | `.burn-ring` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [home/burn.css:71](discprobe/web/home/burn.css#L71) | `.burn-ring>span` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [home/burn.css:78](discprobe/web/home/burn.css#L78) | `.burn-toast` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/burn.css:95](discprobe/web/home/burn.css#L95) | `.burn-checks dd::before` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [home/burn.css:96](discprobe/web/home/burn.css#L96) | `.burn-checks dd[data-s="good"]::before` | `border-radius: 0` | 保留直角，用于明确取消圆角的状态 |
| 字体 | [home/curve-edit.css:3](discprobe/web/home/curve-edit.css#L3) | `.curve-edit svg text` | `font: 14px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/curve-edit.css:13](discprobe/web/home/curve-edit.css#L13) | `.curve-controls input` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/curve-edit.css:13](discprobe/web/home/curve-edit.css#L13) | `.curve-controls input` | `font: inherit` | 保留继承或重置 |
| 阴影 | [home/curve-edit.css:19](discprobe/web/home/curve-edit.css#L19) | `.curve-actions button` | `box-shadow: none` | 保留主动清零 |
| 字体 | [home/curve-edit.css:27](discprobe/web/home/curve-edit.css#L27) | `.curve-edit pre` | `font: 14px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/design.css:31](discprobe/web/home/design.css#L31) | `.ws-title .sub` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/design.css:31](discprobe/web/home/design.css#L31) | `.ws-title .sub` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:33](discprobe/web/home/design.css#L33) | `.ws-title .dirty` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [home/design.css:53](discprobe/web/home/design.css#L53) | `.ev` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:55](discprobe/web/home/design.css#L55) | `.ib` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/design.css:60](discprobe/web/home/design.css#L60) | `.col h3 .layer-select` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/design.css:62](discprobe/web/home/design.css#L62) | `.sbtn` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/design.css:62](discprobe/web/home/design.css#L62) | `.sbtn` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/design.css:77](discprobe/web/home/design.css#L77) | `.lay` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:80](discprobe/web/home/design.css#L80) | `.lay canvas, .lay .fxmark` | `border-radius: 2px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/design.css:86](discprobe/web/home/design.css#L86) | `.lay.over` | `box-shadow: inset 0 2px 0 var(--copper)` | 状态描边或局部光效，先核对用途 |
| 圆角 | [home/design.css:93](discprobe/web/home/design.css#L93) | `.ctl .num, .fbar input, .xyz input` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/design.css:93](discprobe/web/home/design.css#L93) | `.ctl .num, .fbar input, .xyz input` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/design.css:98](discprobe/web/home/design.css#L98) | `input[type="range"].rng::-webkit-slider-thumb` | `border-radius: 2px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:99](discprobe/web/home/design.css#L99) | `input[type="range"].rng::-moz-range-thumb` | `border-radius: 2px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:101](discprobe/web/home/design.css#L101) | `.seg` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/design.css:102](discprobe/web/home/design.css#L102) | `.seg button` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/design.css:114](discprobe/web/home/design.css#L114) | `select.sel` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/design.css:114](discprobe/web/home/design.css#L114) | `select.sel` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/design.css:120](discprobe/web/home/design.css#L120) | `.sw` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:121](discprobe/web/home/design.css#L121) | `.sw::after` | `border-radius: 2px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:128](discprobe/web/home/design.css#L128) | `.scene` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/design.css:141](discprobe/web/home/design.css#L141) | `.scene text` | `font: 600 11px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/design.css:145](discprobe/web/home/design.css#L145) | `.swatch` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:150](discprobe/web/home/design.css#L150) | `.fx-opt` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/design.css:150](discprobe/web/home/design.css#L150) | `.fx-opt` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/design.css:162](discprobe/web/home/design.css#L162) | `.ws .ed-panel-shadow` | `border-radius: var(--panel-radius)` | 核对现有变量，第二层对齐 `--radius` |
| 阴影 | [home/design.css:162](discprobe/web/home/design.css#L162) | `.ws .ed-panel-shadow` | `box-shadow: var(--glass-far,var(--glass-desk))` | 沿用场景投影变量，随烤图联合核对 |
| 圆角 | [home/design.css:164](discprobe/web/home/design.css#L164) | `.ws > .ed-layer-fade` | `border-radius: 0 0 var(--panel-radius) var(--panel-radius)` | 核对现有变量，第二层对齐 `--radius` |
| 圆角 | [home/design.css:176](discprobe/web/home/design.css#L176) | `.cv .ed-disc-shadow` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [home/design.css:185](discprobe/web/home/design.css#L185) | `.tb` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:189](discprobe/web/home/design.css#L189) | `.zoomr` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/design.css:189](discprobe/web/home/design.css#L189) | `.zoomr` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/design.css:191](discprobe/web/home/design.css#L191) | `.cv-note` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:199](discprobe/web/home/design.css#L199) | `.dropzone` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:203](discprobe/web/home/design.css#L203) | `.fbar` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/design.css:203](discprobe/web/home/design.css#L203) | `.fbar` | `box-shadow: 0 6px 18px rgb(0 0 0 / .12)` | 核对所属平面和光向，再归入纸面或场景投影 |
| 圆角 | [home/design.css:215](discprobe/web/home/design.css#L215) | `.tilt` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:219](discprobe/web/home/design.css#L219) | `.loupe` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 阴影 | [home/design.css:219](discprobe/web/home/design.css#L219) | `.loupe` | `box-shadow: 0 6px 20px rgb(0 0 0 / .18)` | 核对所属平面和光向，再归入纸面或场景投影 |
| 圆角 | [home/design.css:222](discprobe/web/home/design.css#L222) | `.loupe small` | `border-radius: 2px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:225](discprobe/web/home/design.css#L225) | `.dflyer` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [home/design.css:226](discprobe/web/home/design.css#L226) | `.dflyer::after` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [home/design.css:228](discprobe/web/home/design.css#L228) | `.toast` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:242](discprobe/web/home/design.css#L242) | `.ws :is(.col-r, .col-l)` | `border-radius: var(--panel-radius)` | 核对现有变量，第二层对齐 `--radius` |
| 阴影 | [home/design.css:243](discprobe/web/home/design.css#L243) | `.ws.pv .col-r` | `box-shadow: var(--glass-far,var(--glass-desk))` | 沿用场景投影变量，随烤图联合核对 |
| 圆角 | [home/design.css:249](discprobe/web/home/design.css#L249) | `.ws .ed-tip` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/design.css:249](discprobe/web/home/design.css#L249) | `.ws .ed-tip` | `box-shadow: var(--glass-near,var(--glass-drive))` | 沿用场景投影变量，随烤图联合核对 |
| 字体 | [home/design.css:249](discprobe/web/home/design.css#L249) | `.ws .ed-tip` | `font: 14px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/design.css:251](discprobe/web/home/design.css#L251) | `.ws .ed-tip kbd` | `font: 12px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/design.css:263](discprobe/web/home/design.css#L263) | `.ws .ed-mask` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:264](discprobe/web/home/design.css#L264) | `.ws .ed-mask canvas` | `border-radius: 2px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:267](discprobe/web/home/design.css#L267) | `.ws .ed-mask input,.ws .lay input` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/design.css:267](discprobe/web/home/design.css#L267) | `.ws .ed-mask input,.ws .lay input` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/design.css:269](discprobe/web/home/design.css#L269) | `.ws .ed-options` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/design.css:269](discprobe/web/home/design.css#L269) | `.ws .ed-options` | `box-shadow: var(--glass-near,var(--glass-drive))` | 沿用场景投影变量，随烤图联合核对 |
| 圆角 | [home/design.css:271](discprobe/web/home/design.css#L271) | `.ws .ed-options input[type=number]` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/design.css:271](discprobe/web/home/design.css#L271) | `.ws .ed-options input[type=number]` | `font: 14px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/design.css:272](discprobe/web/home/design.css#L272) | `.ws .ed-options select` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/design.css:272](discprobe/web/home/design.css#L272) | `.ws .ed-options select` | `font: 14px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 阴影 | [home/design.css:281](discprobe/web/home/design.css#L281) | `.ws .fbar` | `box-shadow: var(--glass-near,var(--glass-drive))` | 沿用场景投影变量，随烤图联合核对 |
| 圆角 | [home/design.css:312](discprobe/web/home/design.css#L312) | `.ws .ed-materials input:not([type=checkbox]),.ws .ed-materials select` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/design.css:312](discprobe/web/home/design.css#L312) | `.ws .ed-materials input:not([type=checkbox]),.ws .ed-materials select` | `font: 14px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/design.css:316](discprobe/web/home/design.css#L316) | `.ws .ed-swatches button` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:333](discprobe/web/home/design.css#L333) | `.ws .ed-rig-opt` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/design.css:333](discprobe/web/home/design.css#L333) | `.ws .ed-rig-opt` | `font: inherit` | 保留继承或重置 |
| 字体 | [home/design.css:359](discprobe/web/home/design.css#L359) | `.ws .ed-tone output` | `font: 13px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/design.css:389](discprobe/web/home/design.css#L389) | `.ws .ed-current-chip` | `border-radius: 2px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:398](discprobe/web/home/design.css#L398) | `.ws .ed-materials select` | `border-radius: 0` | 保留直角，用于明确取消圆角的状态 |
| 圆角 | [home/design.css:402](discprobe/web/home/design.css#L402) | `.ws .ed-tone input[type=range]::-webkit-slider-thumb` | `border-radius: 2px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:405](discprobe/web/home/design.css#L405) | `.ws .ed-tone input[type=range]::-moz-range-thumb` | `border-radius: 2px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/design.css:477](discprobe/web/home/design.css#L477) | `.ws .grp` | `border-radius: 6px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/design/colour-shoot-guide.css:9](discprobe/web/home/design/colour-shoot-guide.css#L9) | `.colour-shoot-guide svg text` | `font: 12px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/design/colour-shoot-guide.css:13](discprobe/web/home/design/colour-shoot-guide.css#L13) | `.colour-shoot-guide code` | `font-family: var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/design/disc-files.css:2](discprobe/web/home/design/disc-files.css#L2) | `.disc-files-step input, .disc-files-step select` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/design/disc-files.css:2](discprobe/web/home/design/disc-files.css#L2) | `.disc-files-step input, .disc-files-step select` | `font: inherit` | 保留继承或重置 |
| 字体 | [home/design/disc-files.css:3](discprobe/web/home/design/disc-files.css#L3) | `.disc-files-step input[type="text"]` | `font-family: var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/dev-burn.html:10](discprobe/web/home/dev-burn.html#L10) | `@font-face` | `font-family: Archivo` | 字形注册；按字体取舍表复核 |
| 深底 | [home/dev-burn.html:11](discprobe/web/home/dev-burn.html#L11) | `:root` | `--ink: #1d1b18` | 核对是否场景或专用底，再决定映射 |
| 字体 | [home/dev-burn.html:11](discprobe/web/home/dev-burn.html#L11) | `:root` | `--font: Archivo,system-ui,"Microsoft YaHei UI",sans-serif` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/dev-burn.html:11](discprobe/web/home/dev-burn.html#L11) | `:root` | `--mono: ui-monospace,"Cascadia Mono",Consolas,monospace` | 数据用 `--font-data` 或原有 `--mono` |
| 深底 | [home/dev-burn.html:12](discprobe/web/home/dev-burn.html#L12) | `:root[data-theme=dark]` | `--paper: #0a1114` | 已是深青色板，保留 |
| 深底 | [home/dev-burn.html:12](discprobe/web/home/dev-burn.html#L12) | `:root[data-theme=dark]` | `--paper-2: #121a1e` | 已是深青色板，保留 |
| 深底 | [home/dev-burn.html:12](discprobe/web/home/dev-burn.html#L12) | `:root[data-theme=dark]` | `--rule: #202d33` | 核对是否场景或专用底，再决定映射 |
| 字体 | [home/dev-burn.html:13](discprobe/web/home/dev-burn.html#L13) | `body` | `font: 16px/1.55 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/dev-burn.html:13](discprobe/web/home/dev-burn.html#L13) | `button,select` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/dev-burn.html:13](discprobe/web/home/dev-burn.html#L13) | `button` | `border-radius: 3px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/dev-burn.html:14](discprobe/web/home/dev-burn.html#L14) | `select` | `border-radius: 3px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/dev-preview.html:5](discprobe/web/home/dev-preview.html#L5) | `@font-face` | `font-family: Archivo` | 字形注册；按字体取舍表复核 |
| 深底 | [home/dev-preview.html:6](discprobe/web/home/dev-preview.html#L6) | `:root` | `--ink: #1d1b18` | 核对是否场景或专用底，再决定映射 |
| 字体 | [home/dev-preview.html:6](discprobe/web/home/dev-preview.html#L6) | `:root` | `--font: Archivo,system-ui,"Microsoft YaHei UI",sans-serif` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/dev-preview.html:6](discprobe/web/home/dev-preview.html#L6) | `:root` | `--mono: ui-monospace,Consolas,monospace` | 数据用 `--font-data` 或原有 `--mono` |
| 深底 | [home/dev-preview.html:7](discprobe/web/home/dev-preview.html#L7) | `:root[data-theme=dark]` | `--paper: #0a1114` | 已是深青色板，保留 |
| 深底 | [home/dev-preview.html:7](discprobe/web/home/dev-preview.html#L7) | `:root[data-theme=dark]` | `--paper-2: #121a1e` | 已是深青色板，保留 |
| 深底 | [home/dev-preview.html:7](discprobe/web/home/dev-preview.html#L7) | `:root[data-theme=dark]` | `--rule: #202d33` | 核对是否场景或专用底，再决定映射 |
| 字体 | [home/dev-preview.html:8](discprobe/web/home/dev-preview.html#L8) | `body` | `font: 16px/1.55 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/dev-preview.html:8](discprobe/web/home/dev-preview.html#L8) | `button,select` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/dev-preview.html:8](discprobe/web/home/dev-preview.html#L8) | `button,select` | `border-radius: 3px` | `var(--radius)`（2px）；独立形状须核对 |
| 深底 | [home/faxnews.css:4](discprobe/web/home/faxnews.css#L4) | `.fx` | `--fx-ink: #24211c` | 核对是否场景或专用底，再决定映射 |
| 深底 | [home/faxnews.css:6](discprobe/web/home/faxnews.css#L6) | `:root[data-theme="dark"] .fx` | `--fx-ink: #22231f` | 核对是否场景或专用底，再决定映射 |
| 字体 | [home/faxnews.css:21](discprobe/web/home/faxnews.css#L21) | `.fx-lcd` | `font-family: var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/faxnews.css:26](discprobe/web/home/faxnews.css#L26) | `.fx-key` | `border-radius: 6px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/faxnews.css:26](discprobe/web/home/faxnews.css#L26) | `.fx-key` | `font: 700 22px/1 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 深底 | [home/faxnews.css:28](discprobe/web/home/faxnews.css#L28) | `.fx-key.down` | `background: rgb(0 0 0 / .2)` | 局部叠层或渐变，按用途核对 |
| 圆角 | [home/faxnews.css:29](discprobe/web/home/faxnews.css#L29) | `.fx-key.start.down` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 深底 | [home/faxnews.css:31](discprobe/web/home/faxnews.css#L31) | `:root[data-theme="dark"] .fx-key.down` | `background: rgb(0 0 0 / .4)` | 局部叠层或渐变，按用途核对 |
| 阴影 | [home/faxnews.css:42](discprobe/web/home/faxnews.css#L42) | `.fx-paper, .fx-notice` | `box-shadow: -14px 18px 40px rgb(40 30 15 / .16)` | `var(--shadow-sheet)`，暂沿用纸色和夜色值 |
| 深底 | [home/faxnews.css:43](discprobe/web/home/faxnews.css#L43) | `.fx-paper, .fx-notice` | `background-image: repeating-linear-gradient(0deg, transparent 0 3px, rgb(0 0 0 / .018) 3px 4px)` | 局部叠层或渐变，按用途核对 |
| 阴影 | [home/faxnews.css:45](discprobe/web/home/faxnews.css#L45) | `:root[data-theme="dark"] :is(.fx-paper, .fx-notice)` | `box-shadow: -14px 18px 40px rgb(0 0 0 / .4)` | `var(--shadow-sheet)`，暂沿用纸色和夜色值 |
| 字体 | [home/faxnews.css:48](discprobe/web/home/faxnews.css#L48) | `.fx-mast h1` | `font: 800 clamp(40px, 5.4vw, 76px)/1 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/faxnews.css:51](discprobe/web/home/faxnews.css#L51) | `.fx-stamp` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/faxnews.css:52](discprobe/web/home/faxnews.css#L52) | `.fx-stamp` | `font: 800 15px/1.3 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/faxnews.css:54](discprobe/web/home/faxnews.css#L54) | `.fx-lead h2` | `font: 800 clamp(28px, 3.4vw, 46px)/1.08 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/faxnews.css:55](discprobe/web/home/faxnews.css#L55) | `.fx-kicker` | `font: 600 13px/1.4 var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/faxnews.css:63](discprobe/web/home/faxnews.css#L63) | `.fx-sect` | `font: 800 14px/1.3 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/faxnews.css:66](discprobe/web/home/faxnews.css#L66) | `.fx-story h4` | `font: 750 18px/1.25 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/faxnews.css:71](discprobe/web/home/faxnews.css#L71) | `.fx-byline` | `font: 500 12px/1.4 var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/faxnews.css:74](discprobe/web/home/faxnews.css#L74) | `.fx-ad h4` | `font: 800 22px/1.1 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/faxnews.css:77](discprobe/web/home/faxnews.css#L77) | `.fx-ad-new` | `font: 800 12px/1 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/faxnews.css:77](discprobe/web/home/faxnews.css#L77) | `.fx-ad-new` | `border-radius: 2px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/faxnews.css:79](discprobe/web/home/faxnews.css#L79) | `.fx-swatches > i` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 字体 | [home/faxnews.css:80](discprobe/web/home/faxnews.css#L80) | `.fx-ad-price` | `font: 700 14px/1.3 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/faxnews.css:82](discprobe/web/home/faxnews.css#L82) | `.fx-ordered` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/faxnews.css:83](discprobe/web/home/faxnews.css#L83) | `.fx-ordered` | `font: 800 18px/1.2 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/faxnews.css:91](discprobe/web/home/faxnews.css#L91) | `.fx-halftone` | `border-radius: 2px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/faxnews.css:109](discprobe/web/home/faxnews.css#L109) | `.fx-btn` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/faxnews.css:110](discprobe/web/home/faxnews.css#L110) | `.fx-btn` | `font: 600 15px/1 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/faxnews.css:124](discprobe/web/home/faxnews.css#L124) | `.fx-slip-kicker` | `font: 800 14px/1.3 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/faxnews.css:125](discprobe/web/home/faxnews.css#L125) | `.fx-slip h2` | `font: 800 30px/1.15 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 深底 | [home/faxnews.css:127](discprobe/web/home/faxnews.css#L127) | `.fx-slip-detail` | `background: rgb(0 0 0 / .05)` | 局部叠层或渐变，按用途核对 |
| 字体 | [home/faxnews.css:127](discprobe/web/home/faxnews.css#L127) | `.fx-slip-detail` | `font: 13px/1.5 var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/faxnews.css:128](discprobe/web/home/faxnews.css#L128) | `.fx-slip-src` | `font: 13px/1.4 var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/faxnews.css:132](discprobe/web/home/faxnews.css#L132) | `.fx-notice h2` | `font: 800 28px/1.15 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/faxnews.css:133](discprobe/web/home/faxnews.css#L133) | `.fx-notice h3` | `font: 750 15px/1.3 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/faxnews.css:137](discprobe/web/home/faxnews.css#L137) | `.fx-src input` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/faxnews.css:137](discprobe/web/home/faxnews.css#L137) | `.fx-src input` | `font: 14px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/faxnews.css:145](discprobe/web/home/faxnews.css#L145) | `.fx-parcel` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/faxnews.css:146](discprobe/web/home/faxnews.css#L146) | `.fx-parcel h3` | `font: 800 17px/1.2 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/footer.css:18](discprobe/web/home/footer.css#L18) | `.bar > #next` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/footer.css:46](discprobe/web/home/footer.css#L46) | `.bar > .next-side` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/footer.css:49](discprobe/web/home/footer.css#L49) | `.bar > .next-side` | `font: inherit` | 保留继承或重置 |
| 阴影 | [home/footer.css:74](discprobe/web/home/footer.css#L74) | `.bar > :is(#next, .next-side), .bar .next-confirm .kit-slide-track` | `box-shadow: var(--footer-lift)` | 核对所属平面和光向，再归入纸面或场景投影 |
| 阴影 | [home/footer.css:78](discprobe/web/home/footer.css#L78) | `.bar > :is(#next, .next-side):active:enabled` | `box-shadow: var(--footer-pressed)` | 核对所属平面和光向，再归入纸面或场景投影 |
| 阴影 | [home/footer.css:82](discprobe/web/home/footer.css#L82) | `.bar .next-confirm .kit-slide-track[data-disabled="false"]:is([data-dragging="true"], :has(.kit-slide-knob:active))` | `box-shadow: var(--footer-pressed)` | 核对所属平面和光向，再归入纸面或场景投影 |
| 圆角 | [home/footer.css:112](discprobe/web/home/footer.css#L112) | `#drivebar` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/footer.css:120](discprobe/web/home/footer.css#L120) | `:root[data-corner-weight="b"] #drivebar` | `box-shadow: var(--footer-lift)` | 核对所属平面和光向，再归入纸面或场景投影 |
| 圆角 | [home/footer.css:129](discprobe/web/home/footer.css#L129) | `.drive-dot` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [home/footer.css:170](discprobe/web/home/footer.css#L170) | `.bar > #next-why` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/guide.css:5](discprobe/web/home/guide.css#L5) | `.startguide` | `font: 400 16px / 1.6 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/guide.css:8](discprobe/web/home/guide.css#L8) | `.sg-bar h2` | `font: 800 clamp(22px, 3vw, 32px) / 1.2 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/guide.css:12](discprobe/web/home/guide.css#L12) | `.startguide h3` | `font: 800 20px / 1.3 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/guide.css:13](discprobe/web/home/guide.css#L13) | `.startguide h4` | `font: 700 16px / 1.4 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/guide.css:17](discprobe/web/home/guide.css#L17) | `.sg-btn` | `font: 600 16px / 1.3 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/guide.css:18](discprobe/web/home/guide.css#L18) | `.sg-btn` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/guide.css:39](discprobe/web/home/guide.css#L39) | `.sg-pic text` | `font: 600 22px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/guide.css:59](discprobe/web/home/guide.css#L59) | `.sg-tick` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 字体 | [home/guide.css:67](discprobe/web/home/guide.css#L67) | `.sg-data` | `font: 400 16px / 1.5 var(--mono, ui-monospace, "Cascadia Mono", Consolas, monospace)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/guide.css:70](discprobe/web/home/guide.css#L70) | `.sg-search textarea` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/guide.css:71](discprobe/web/home/guide.css#L71) | `.sg-search textarea` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/guide.css:82](discprobe/web/home/guide.css#L82) | `#lobby-guide button` | `font: 700 1em var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/guide.css:85](discprobe/web/home/guide.css#L85) | `.set-row.set-guide button` | `font: 600 16px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/guide.css:85](discprobe/web/home/guide.css#L85) | `.set-row.set-guide button` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/index.html:41](discprobe/web/home/index.html#L41) | `@font-face` | `font-family: "Archivo"` | 字形注册；按字体取舍表复核 |
| 深底 | [home/index.html:48](discprobe/web/home/index.html#L48) | `:root` | `--ink: #1d1b18` | 核对是否场景或专用底，再决定映射 |
| 阴影 | [home/index.html:64](discprobe/web/home/index.html#L64) | `:root` | `--glass-desk: calc(-44 * var(--mm)) calc(24 * var(--mm)) calc(10 * var(--mm)) var(--glass-ink)` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/index.html:65](discprobe/web/home/index.html#L65) | `:root` | `--glass-drive: calc(-4 * var(--mm)) calc(2.2 * var(--mm)) calc(2.4 * var(--mm)) var(--glass-ink)` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/index.html:66](discprobe/web/home/index.html#L66) | `:root` | `--glass-desk-drop: drop-shadow(calc(-44 * var(--mm)) calc(24 * var(--mm)) calc(3.5 * var(--mm)) var(--glass-ink))` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/index.html:67](discprobe/web/home/index.html#L67) | `:root` | `--glass-drive-drop: drop-shadow(calc(-4 * var(--mm)) calc(2.2 * var(--mm)) calc(1.2 * var(--mm)) var(--glass-ink))` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/index.html:68](discprobe/web/home/index.html#L68) | `:root` | `--glass-edge: 0 0 0 transparent` | 状态描边或局部光效，先核对用途 |
| 阴影 | [home/index.html:68](discprobe/web/home/index.html#L68) | `:root` | `--glass-edge-drop: drop-shadow(0 0 0 transparent)` | 核对所属平面和光向，再归入纸面或场景投影 |
| 阴影 | [home/index.html:70](discprobe/web/home/index.html#L70) | `:root` | `--paper-desk: calc(-3 * var(--mm)) calc(1.7 * var(--mm)) calc(3 * var(--mm)) var(--glass-ink)` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/index.html:71](discprobe/web/home/index.html#L71) | `:root` | `--envelope-desk-drop: drop-shadow(calc(-4 * var(--mm)) calc(2.2 * var(--mm)) calc(1.6 * var(--mm)) var(--glass-ink))` | 沿用场景投影变量，随烤图联合核对 |
| 字体 | [home/index.html:78](discprobe/web/home/index.html#L78) | `:root` | `--font: "Archivo", system-ui, "Microsoft YaHei UI", "PingFang SC", sans-serif` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/index.html:79](discprobe/web/home/index.html#L79) | `:root` | `--mono: ui-monospace, "Cascadia Mono", Consolas, monospace` | 数据用 `--font-data` 或原有 `--mono` |
| 深底 | [home/index.html:90](discprobe/web/home/index.html#L90) | `:root[data-theme="dark"]` | `--paper: #0a1114` | 已是深青色板，保留 |
| 深底 | [home/index.html:90](discprobe/web/home/index.html#L90) | `:root[data-theme="dark"]` | `--paper-2: #121a1e` | 已是深青色板，保留 |
| 深底 | [home/index.html:91](discprobe/web/home/index.html#L91) | `:root[data-theme="dark"]` | `--rule: #202d33` | 核对是否场景或专用底，再决定映射 |
| 深底 | [home/index.html:94](discprobe/web/home/index.html#L94) | `:root[data-theme="dark"]` | `--lit-ink: #22231f` | 核对是否场景或专用底，再决定映射 |
| 阴影 | [home/index.html:96](discprobe/web/home/index.html#L96) | `:root[data-theme="dark"]` | `--glass-edge: inset -1px 1px 0 rgb(255 255 255 / .1)` | 状态描边或局部光效，先核对用途 |
| 阴影 | [home/index.html:96](discprobe/web/home/index.html#L96) | `:root[data-theme="dark"]` | `--glass-edge-drop: drop-shadow(1px -1px 0 rgb(255 255 255 / .12))` | 核对所属平面和光向，再归入纸面或场景投影 |
| 字体 | [home/index.html:107](discprobe/web/home/index.html#L107) | `body` | `font: 400 16px/1.55 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 深底 | [home/index.html:109](discprobe/web/home/index.html#L109) | `:root[data-theme="dark"] ::selection` | `background: #303e44` | 核对是否场景或专用底，再决定映射 |
| 字体 | [home/index.html:111](discprobe/web/home/index.html#L111) | `button` | `font: inherit` | 保留继承或重置 |
| 阴影 | [home/index.html:174](discprobe/web/home/index.html#L174) | `:root[data-home="library"]:is(:not([data-mode]), [data-mode=""]) .layer.burner :is(.body, .slot-shadow)` | `filter: drop-shadow(calc(40 * var(--drive-mm)) calc(22 * var(--drive-mm)) calc(3.5 * var(--drive-mm)) var(--glass-ink))` | 沿用场景投影变量，随烤图联合核对 |
| 圆角 | [home/index.html:235](discprobe/web/home/index.html#L235) | `.set-menu` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/index.html:242](discprobe/web/home/index.html#L242) | `.keys-card` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/index.html:247](discprobe/web/home/index.html#L247) | `.keys-card kbd` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/index.html:248](discprobe/web/home/index.html#L248) | `.keys-card kbd` | `font: 600 13px/1.4 var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/index.html:252](discprobe/web/home/index.html#L252) | `.set-seg` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/index.html:253](discprobe/web/home/index.html#L253) | `.set-seg button` | `font: 600 14px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/index.html:332](discprobe/web/home/index.html#L332) | `.btn` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/index.html:340](discprobe/web/home/index.html#L340) | `.kind` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/index.html:343](discprobe/web/home/index.html#L343) | `.tools .drive-entry` | `font: inherit` | 保留继承或重置 |
| 字体 | [home/index.html:368](discprobe/web/home/index.html#L368) | `.next-key kbd` | `font: 600 10px/1 var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/index.html:375](discprobe/web/home/index.html#L375) | `.key-cap` | `font: 600 10px/14px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/index.html:375](discprobe/web/home/index.html#L375) | `.key-cap` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/index.html:416](discprobe/web/home/index.html#L416) | `.cal .cal-cmd` | `font: 13px/1.5 var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/index.html:417](discprobe/web/home/index.html#L417) | `.cal .cal-cmd` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/index.html:438](discprobe/web/home/index.html#L438) | `.cal-ruler .line` | `border-radius: 0` | 保留直角，用于明确取消圆角的状态 |
| 字体 | [home/index.html:443](discprobe/web/home/index.html#L443) | `.cal-ruler .len` | `font: 12px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/index.html:463](discprobe/web/home/index.html#L463) | `:root.cal-staged .cal` | `border-radius: 2px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/index.html:463](discprobe/web/home/index.html#L463) | `:root.cal-staged .cal` | `box-shadow: var(--paper-desk)` | 沿用场景投影变量，随烤图联合核对 |
| 圆角 | [home/index.html:484](discprobe/web/home/index.html#L484) | `.cs-label` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/index.html:485](discprobe/web/home/index.html#L485) | `.cs-label` | `font: 14px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/index.html:496](discprobe/web/home/index.html#L496) | `.cal .cal-tape` | `font: 14px/1.7 var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/index.html:501](discprobe/web/home/index.html#L501) | `.cal svg.chart text` | `font: 13px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/index.html:518](discprobe/web/home/index.html#L518) | `.cal .cal-stamp b` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/index.html:528](discprobe/web/home/index.html#L528) | `.cal-callback` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/index.html:530](discprobe/web/home/index.html#L530) | `.cal-callback button` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/index.html:530](discprobe/web/home/index.html#L530) | `.cal-callback button` | `font: inherit` | 保留继承或重置 |
| 字体 | [home/index.html:542](discprobe/web/home/index.html#L542) | `.cal details pre` | `font: 14px/1.6 var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/index.html:546](discprobe/web/home/index.html#L546) | `.cal .cal-aside code` | `font: 13px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/index.html:549](discprobe/web/home/index.html#L549) | `.cal .choice` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/index.html:557](discprobe/web/home/index.html#L557) | `.cal .note` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/index.html:566](discprobe/web/home/index.html#L566) | `.cal .demo` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/index.html:566](discprobe/web/home/index.html#L566) | `.cal .demo` | `font: inherit` | 保留继承或重置 |
| 字体 | [home/index.html:571](discprobe/web/home/index.html#L571) | `.cal .chart text` | `font: 13px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/index.html:581](discprobe/web/home/index.html#L581) | `.cal .name-field :is(input, select)` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/index.html:584](discprobe/web/home/index.html#L584) | `.cal .count-input input` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/index.html:584](discprobe/web/home/index.html#L584) | `.cal .count-input input` | `font: 600 22px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/index.html:589](discprobe/web/home/index.html#L589) | `.job-name` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/index.html:597](discprobe/web/home/index.html#L597) | `.job-bar` | `border-radius: 2px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/index.html:607](discprobe/web/home/index.html#L607) | `.job-bar::after` | `box-shadow: 0 0 6px rgba(255, 255, 255, .6)` | 状态描边或局部光效，先核对用途 |
| 阴影 | [home/index.html:612](discprobe/web/home/index.html#L612) | `:root[data-motion="off"] .job-bar::after` | `box-shadow: none` | 保留主动清零 |
| 字体 | [home/index.html:684](discprobe/web/home/index.html#L684) | `.floor-log` | `font: 600 15px/1.5 var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/index.html:692](discprobe/web/home/index.html#L692) | `.floor-log .fl-title` | `font: 800 34px/1.12 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/index.html:709](discprobe/web/home/index.html#L709) | `.flyer .face` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 阴影 | [home/index.html:711](discprobe/web/home/index.html#L711) | `.flyer .face` | `box-shadow: inset 0 0 0 1.5px var(--ink), inset 0 0 0 9px color-mix(in srgb, var(--paper) 80%, transparent)` | 状态描边或局部光效，先核对用途 |
| 圆角 | [home/index.html:712](discprobe/web/home/index.html#L712) | `.flyer .face::before` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 阴影 | [home/index.html:712](discprobe/web/home/index.html#L712) | `.flyer .face::before` | `box-shadow: 0 0 0 1px var(--ink-3)` | 状态描边或局部光效，先核对用途 |
| 字体 | [home/index.html:714](discprobe/web/home/index.html#L714) | `.flyer .print text` | `font: 800 7.6px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/index.html:735](discprobe/web/home/index.html#L735) | `.drive-led` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 阴影 | [home/index.html:735](discprobe/web/home/index.html#L735) | `.drive-led` | `box-shadow: 0 0 8px 2px #f0a64088` | 状态描边或局部光效，先核对用途 |
| 圆角 | [home/index.html:739](discprobe/web/home/index.html#L739) | `.cal .placed` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/index.html:739](discprobe/web/home/index.html#L739) | `.cal .placed` | `font: 600 18px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/kit/kit-preview.html:12](discprobe/web/home/kit/kit-preview.html#L12) | `@font-face` | `font-family: "Archivo"` | 字形注册；按字体取舍表复核 |
| 深底 | [home/kit/kit-preview.html:16](discprobe/web/home/kit/kit-preview.html#L16) | `:root` | `--ink: #1d1b18` | 核对是否场景或专用底，再决定映射 |
| 阴影 | [home/kit/kit-preview.html:32](discprobe/web/home/kit/kit-preview.html#L32) | `:root` | `--glass-desk: calc(-44 * var(--mm)) calc(24 * var(--mm)) calc(10 * var(--mm)) var(--glass-ink)` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/kit/kit-preview.html:33](discprobe/web/home/kit/kit-preview.html#L33) | `:root` | `--glass-drive: calc(-4 * var(--mm)) calc(2.2 * var(--mm)) calc(2.4 * var(--mm)) var(--glass-ink)` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/kit/kit-preview.html:34](discprobe/web/home/kit/kit-preview.html#L34) | `:root` | `--glass-desk-drop: drop-shadow(calc(-44 * var(--mm)) calc(24 * var(--mm)) calc(3.5 * var(--mm)) var(--glass-ink))` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/kit/kit-preview.html:35](discprobe/web/home/kit/kit-preview.html#L35) | `:root` | `--glass-drive-drop: drop-shadow(calc(-4 * var(--mm)) calc(2.2 * var(--mm)) calc(1.2 * var(--mm)) var(--glass-ink))` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/kit/kit-preview.html:36](discprobe/web/home/kit/kit-preview.html#L36) | `:root` | `--glass-edge: 0 0 0 transparent` | 状态描边或局部光效，先核对用途 |
| 阴影 | [home/kit/kit-preview.html:36](discprobe/web/home/kit/kit-preview.html#L36) | `:root` | `--glass-edge-drop: drop-shadow(0 0 0 transparent)` | 核对所属平面和光向，再归入纸面或场景投影 |
| 阴影 | [home/kit/kit-preview.html:38](discprobe/web/home/kit/kit-preview.html#L38) | `:root` | `--paper-desk: calc(-3 * var(--mm)) calc(1.7 * var(--mm)) calc(3 * var(--mm)) var(--glass-ink)` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/kit/kit-preview.html:39](discprobe/web/home/kit/kit-preview.html#L39) | `:root` | `--envelope-desk-drop: drop-shadow(calc(-4 * var(--mm)) calc(2.2 * var(--mm)) calc(1.6 * var(--mm)) var(--glass-ink))` | 沿用场景投影变量，随烤图联合核对 |
| 字体 | [home/kit/kit-preview.html:46](discprobe/web/home/kit/kit-preview.html#L46) | `:root` | `--font: "Archivo", system-ui, "Microsoft YaHei UI", "PingFang SC", sans-serif` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/kit/kit-preview.html:47](discprobe/web/home/kit/kit-preview.html#L47) | `:root` | `--mono: ui-monospace, "Cascadia Mono", Consolas, monospace` | 数据用 `--font-data` 或原有 `--mono` |
| 深底 | [home/kit/kit-preview.html:58](discprobe/web/home/kit/kit-preview.html#L58) | `:root[data-theme="dark"]` | `--paper: #0a1114` | 已是深青色板，保留 |
| 深底 | [home/kit/kit-preview.html:58](discprobe/web/home/kit/kit-preview.html#L58) | `:root[data-theme="dark"]` | `--paper-2: #121a1e` | 已是深青色板，保留 |
| 深底 | [home/kit/kit-preview.html:59](discprobe/web/home/kit/kit-preview.html#L59) | `:root[data-theme="dark"]` | `--rule: #202d33` | 核对是否场景或专用底，再决定映射 |
| 深底 | [home/kit/kit-preview.html:62](discprobe/web/home/kit/kit-preview.html#L62) | `:root[data-theme="dark"]` | `--lit-ink: #22231f` | 核对是否场景或专用底，再决定映射 |
| 阴影 | [home/kit/kit-preview.html:64](discprobe/web/home/kit/kit-preview.html#L64) | `:root[data-theme="dark"]` | `--glass-edge: inset -1px 1px 0 rgb(255 255 255 / .1)` | 状态描边或局部光效，先核对用途 |
| 阴影 | [home/kit/kit-preview.html:64](discprobe/web/home/kit/kit-preview.html#L64) | `:root[data-theme="dark"]` | `--glass-edge-drop: drop-shadow(1px -1px 0 rgb(255 255 255 / .12))` | 核对所属平面和光向，再归入纸面或场景投影 |
| 深底 | [home/kit/kit-preview.html:73](discprobe/web/home/kit/kit-preview.html#L73) | `.kit-preview-theme[data-theme="dark"]` | `--paper: #0a1114` | 已是深青色板，保留 |
| 深底 | [home/kit/kit-preview.html:73](discprobe/web/home/kit/kit-preview.html#L73) | `.kit-preview-theme[data-theme="dark"]` | `--paper-2: #121a1e` | 已是深青色板，保留 |
| 深底 | [home/kit/kit-preview.html:74](discprobe/web/home/kit/kit-preview.html#L74) | `.kit-preview-theme[data-theme="dark"]` | `--rule: #202d33` | 核对是否场景或专用底，再决定映射 |
| 阴影 | [home/kit/kit-preview.html:77](discprobe/web/home/kit/kit-preview.html#L77) | `.kit-preview-theme[data-theme="dark"]` | `--glass-edge: inset -1px 1px 0 rgb(255 255 255 / .1)` | 状态描边或局部光效，先核对用途 |
| 阴影 | [home/kit/kit-preview.html:77](discprobe/web/home/kit/kit-preview.html#L77) | `.kit-preview-theme[data-theme="dark"]` | `--glass-edge-drop: drop-shadow(1px -1px 0 rgb(255 255 255 / .12))` | 核对所属平面和光向，再归入纸面或场景投影 |
| 字体 | [home/kit/kit.css:6](discprobe/web/home/kit/kit.css#L6) | `.kit-status, .kit-devices, .kit-slide, .kit-ring-button` | `font-family: var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/kit/kit.css:27](discprobe/web/home/kit/kit.css#L27) | `.kit-status-event` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/kit/kit.css:28](discprobe/web/home/kit/kit.css#L28) | `.kit-status-event` | `box-shadow: var(--glass-desk, none)` | 沿用场景投影变量，随烤图联合核对 |
| 圆角 | [home/kit/kit.css:38](discprobe/web/home/kit/kit.css#L38) | `.kit-status-tip` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/kit/kit.css:51](discprobe/web/home/kit/kit.css#L51) | `.kit-text-button, .kit-ring-button, .kit-preview button` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/kit/kit.css:51](discprobe/web/home/kit/kit.css#L51) | `.kit-text-button, .kit-ring-button, .kit-preview button` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/kit/kit.css:52](discprobe/web/home/kit/kit.css#L52) | `.kit-text-button, .kit-ring-button, .kit-preview button` | `box-shadow: var(--glass-desk, none)` | 沿用场景投影变量，随烤图联合核对 |
| 圆角 | [home/kit/kit.css:66](discprobe/web/home/kit/kit.css#L66) | `.kit-slide-track` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/kit/kit.css:66](discprobe/web/home/kit/kit.css#L66) | `.kit-slide-track` | `box-shadow: var(--glass-desk, none)` | 沿用场景投影变量，随烤图联合核对 |
| 圆角 | [home/kit/kit.css:71](discprobe/web/home/kit/kit.css#L71) | `.kit-slide-knob` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/kit/kit.css:106](discprobe/web/home/kit/kit.css#L106) | `.kit-preview` | `font: 400 16px/1.55 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/kit/kit.css:125](discprobe/web/home/kit/kit.css#L125) | `.kit-preview-numbers .kit-flip` | `font: 500 1.5rem/1.5 var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/kit/removal.css:8](discprobe/web/home/kit/removal.css#L8) | `.dp-removal` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/kit/removal.css:11](discprobe/web/home/kit/removal.css#L11) | `.dp-removal` | `box-shadow: var(--glass-desk)` | 沿用场景投影变量，随烤图联合核对 |
| 字体 | [home/kit/removal.css:12](discprobe/web/home/kit/removal.css#L12) | `.dp-removal` | `font: 16px/1.55 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 深底 | [home/kit/removal.css:14](discprobe/web/home/kit/removal.css#L14) | `.dp-removal::backdrop` | `background: rgb(0 0 0 / .32)` | 局部叠层或渐变，按用途核对 |
| 圆角 | [home/kit/removal.css:24](discprobe/web/home/kit/removal.css#L24) | `.dp-removal button` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/kit/removal.css:27](discprobe/web/home/kit/removal.css#L27) | `.dp-removal button` | `font: 600 15px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/learn/page.css:2](discprobe/web/home/learn/page.css#L2) | `@font-face` | `font-family: Archivo` | 字形注册；按字体取舍表复核 |
| 深底 | [home/learn/page.css:10](discprobe/web/home/learn/page.css#L10) | `:root` | `--ink: #1d1b18` | 核对是否场景或专用底，再决定映射 |
| 字体 | [home/learn/page.css:12](discprobe/web/home/learn/page.css#L12) | `:root` | `--font: Archivo, system-ui, "Microsoft YaHei UI", "PingFang SC", sans-serif` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/learn/page.css:13](discprobe/web/home/learn/page.css#L13) | `:root` | `--mono: ui-monospace, "Cascadia Mono", Consolas, monospace` | 数据用 `--font-data` 或原有 `--mono` |
| 深底 | [home/learn/page.css:17](discprobe/web/home/learn/page.css#L17) | `:root[data-theme="dark"]` | `--paper: #0a1114` | 已是深青色板，保留 |
| 深底 | [home/learn/page.css:17](discprobe/web/home/learn/page.css#L17) | `:root[data-theme="dark"]` | `--paper-2: #121a1e` | 已是深青色板，保留 |
| 深底 | [home/learn/page.css:18](discprobe/web/home/learn/page.css#L18) | `:root[data-theme="dark"]` | `--rule: #202d33` | 核对是否场景或专用底，再决定映射 |
| 字体 | [home/learn/page.css:21](discprobe/web/home/learn/page.css#L21) | `body` | `font: 400 17px/1.65 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/learn/page.css:30](discprobe/web/home/learn/page.css#L30) | `code, pre` | `font-family: var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/learn/page.css:32](discprobe/web/home/learn/page.css#L32) | `pre` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/learn/page.css:34](discprobe/web/home/learn/page.css#L34) | `details` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/lobby.css:2](discprobe/web/home/lobby.css#L2) | `@font-face` | `font-family: "LobbyHand"` | 字形注册；按字体取舍表复核 |
| 字体 | [home/lobby.css:4](discprobe/web/home/lobby.css#L4) | `@font-face` | `font-family: "LobbyHand"` | 字形注册；按字体取舍表复核 |
| 深底 | [home/lobby.css:13](discprobe/web/home/lobby.css#L13) | `.lobby.pw-box-flight::after, .pw-box-shade` | `background: #000` | 核对是否场景或专用底，再决定映射 |
| 字体 | [home/lobby.css:35](discprobe/web/home/lobby.css#L35) | `.lb-label` | `font: 800 calc(var(--h) * .62) / 1 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 阴影 | [home/lobby.css:36](discprobe/web/home/lobby.css#L36) | `.lb-label` | `text-shadow: none` | 保留主动清零 |
| 圆角 | [home/lobby.css:37](discprobe/web/home/lobby.css#L37) | `.lb-label > i` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/lobby.css:47](discprobe/web/home/lobby.css#L47) | `.lb-lamp-hint` | `font: 600 28px / 1.2 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/lobby.css:48](discprobe/web/home/lobby.css#L48) | `.lb-lamp-hint` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/lobby.css:51](discprobe/web/home/lobby.css#L51) | `.lb-rug-greeting` | `font-family: "LobbyHand", sans-serif` | 待定，候选仅保留大厅手写字 |
| 字体 | [home/lobby.css:60](discprobe/web/home/lobby.css#L60) | `.lobby-disc-actions button` | `font: inherit` | 保留继承或重置 |
| 字体 | [home/lobby.css:65](discprobe/web/home/lobby.css#L65) | `#lobby-pending button, #lobby-recent button` | `font: 600 1em var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/lobby.css:68](discprobe/web/home/lobby.css#L68) | `.lb-toast` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/newplan.css:50](discprobe/web/home/newplan.css#L50) | `.np-ver` | `font: 600 .95em var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/newplan.css:55](discprobe/web/home/newplan.css#L55) | `.np-input` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/newplan.css:57](discprobe/web/home/newplan.css#L57) | `.np-name, .np-batch` | `font: 400 1.12em var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/newplan.css:59](discprobe/web/home/newplan.css#L59) | `.np-tab` | `font: 600 .7em var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/newplan.css:59](discprobe/web/home/newplan.css#L59) | `.np-tab` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/newplan.css:62](discprobe/web/home/newplan.css#L62) | `.np-batch-toggle` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/newplan.css:69](discprobe/web/home/newplan.css#L69) | `.np-matches` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/newplan.css:74](discprobe/web/home/newplan.css#L74) | `.np-matches small` | `font: .75em var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/newplan.css:77](discprobe/web/home/newplan.css#L77) | `.np-library` | `font: inherit` | 保留继承或重置 |
| 字体 | [home/newplan.css:81](discprobe/web/home/newplan.css#L81) | `.np-own button` | `font: inherit` | 保留继承或重置 |
| 字体 | [home/newplan.css:89](discprobe/web/home/newplan.css#L89) | `.np-cal-go` | `font: 700 1em var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/newplan.css:90](discprobe/web/home/newplan.css#L90) | `.np-pack` | `font: 600 1.15em var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/newplan.css:107](discprobe/web/home/newplan.css#L107) | `.np-face-text` | `font: 800 27px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/newplan.css:114](discprobe/web/home/newplan.css#L114) | `.np-key text` | `font: 700 19px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/newplan.css:138](discprobe/web/home/newplan.css#L138) | `.np-toast` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 深底 | [home/pastworks-preview.html:13](discprobe/web/home/pastworks-preview.html#L13) | `:root` | `--ink: #1d1b18` | 核对是否场景或专用底，再决定映射 |
| 阴影 | [home/pastworks-preview.html:25](discprobe/web/home/pastworks-preview.html#L25) | `:root` | `--glass-desk: calc(-44 * var(--mm)) calc(24 * var(--mm)) calc(10 * var(--mm)) var(--glass-ink)` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/pastworks-preview.html:26](discprobe/web/home/pastworks-preview.html#L26) | `:root` | `--glass-drive: calc(-4 * var(--mm)) calc(2.2 * var(--mm)) calc(2.4 * var(--mm)) var(--glass-ink)` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/pastworks-preview.html:27](discprobe/web/home/pastworks-preview.html#L27) | `:root` | `--glass-desk-drop: drop-shadow(calc(-44 * var(--mm)) calc(24 * var(--mm)) calc(3.5 * var(--mm)) var(--glass-ink))` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/pastworks-preview.html:28](discprobe/web/home/pastworks-preview.html#L28) | `:root` | `--glass-drive-drop: drop-shadow(calc(-4 * var(--mm)) calc(2.2 * var(--mm)) calc(1.2 * var(--mm)) var(--glass-ink))` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/pastworks-preview.html:29](discprobe/web/home/pastworks-preview.html#L29) | `:root` | `--glass-edge: 0 0 0 transparent` | 状态描边或局部光效，先核对用途 |
| 阴影 | [home/pastworks-preview.html:29](discprobe/web/home/pastworks-preview.html#L29) | `:root` | `--glass-edge-drop: drop-shadow(0 0 0 transparent)` | 核对所属平面和光向，再归入纸面或场景投影 |
| 阴影 | [home/pastworks-preview.html:31](discprobe/web/home/pastworks-preview.html#L31) | `:root` | `--paper-desk: calc(-3 * var(--mm)) calc(1.7 * var(--mm)) calc(3 * var(--mm)) var(--glass-ink)` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/pastworks-preview.html:32](discprobe/web/home/pastworks-preview.html#L32) | `:root` | `--envelope-desk-drop: drop-shadow(calc(-4 * var(--mm)) calc(2.2 * var(--mm)) calc(1.6 * var(--mm)) var(--glass-ink))` | 沿用场景投影变量，随烤图联合核对 |
| 字体 | [home/pastworks-preview.html:38](discprobe/web/home/pastworks-preview.html#L38) | `:root` | `--font: "Archivo", system-ui, "Microsoft YaHei UI", "PingFang SC", sans-serif` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/pastworks-preview.html:39](discprobe/web/home/pastworks-preview.html#L39) | `:root` | `--mono: ui-monospace, "Cascadia Mono", Consolas, monospace` | 数据用 `--font-data` 或原有 `--mono` |
| 深底 | [home/pastworks-preview.html:50](discprobe/web/home/pastworks-preview.html#L50) | `:root[data-theme="dark"]` | `--paper: #0a1114` | 已是深青色板，保留 |
| 深底 | [home/pastworks-preview.html:50](discprobe/web/home/pastworks-preview.html#L50) | `:root[data-theme="dark"]` | `--paper-2: #121a1e` | 已是深青色板，保留 |
| 深底 | [home/pastworks-preview.html:51](discprobe/web/home/pastworks-preview.html#L51) | `:root[data-theme="dark"]` | `--rule: #202d33` | 核对是否场景或专用底，再决定映射 |
| 阴影 | [home/pastworks-preview.html:54](discprobe/web/home/pastworks-preview.html#L54) | `:root[data-theme="dark"]` | `--glass-edge: inset -1px 1px 0 rgb(255 255 255 / .1)` | 状态描边或局部光效，先核对用途 |
| 阴影 | [home/pastworks-preview.html:54](discprobe/web/home/pastworks-preview.html#L54) | `:root[data-theme="dark"]` | `--glass-edge-drop: drop-shadow(1px -1px 0 rgb(255 255 255 / .12))` | 核对所属平面和光向，再归入纸面或场景投影 |
| 字体 | [home/pastworks-preview.html:59](discprobe/web/home/pastworks-preview.html#L59) | `@font-face` | `font-family: Archivo` | 字形注册；按字体取舍表复核 |
| 字体 | [home/pastworks-preview.html:60](discprobe/web/home/pastworks-preview.html#L60) | `body` | `font: 16px / 1.5 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/pastworks-preview.html:61](discprobe/web/home/pastworks-preview.html#L61) | `button` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/pastworks-preview.html:64](discprobe/web/home/pastworks-preview.html#L64) | `.preview-top button, .preview-controls button, .preview-controls summary` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/pastworks-preview.html:65](discprobe/web/home/pastworks-preview.html#L65) | `.preview-top button, .preview-controls button, .preview-controls summary` | `box-shadow: var(--glass-edge), var(--glass-desk)` | 沿用场景投影变量，随烤图联合核对 |
| 圆角 | [home/pastworks-preview.html:68](discprobe/web/home/pastworks-preview.html#L68) | `.preview-controls[open]` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/pastworks-preview.html:77](discprobe/web/home/pastworks-preview.html#L77) | `.preview-result button` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 深底 | [home/pastworks.css:5](discprobe/web/home/pastworks.css#L5) | `:root[data-theme="dark"] .pw` | `background: url(caltop/anim/desk_dark.webp) 0 0 / 384px repeat, radial-gradient(65% 50% at 62% 16%, rgb(120 98 62 / .32), transparent 72%), #0f181c` | 局部叠层或渐变，按用途核对 |
| 深底 | [home/pastworks.css:20](discprobe/web/home/pastworks.css#L20) | `.pw-hole` | `background: radial-gradient(120% 70% at 50% 118%, #6b5638 0, #2a241b 38%, #05080a 72%)` | 局部叠层或渐变，按用途核对 |
| 阴影 | [home/pastworks.css:24](discprobe/web/home/pastworks.css#L24) | `.pw-focus-paper, .pw-paper::before` | `box-shadow: var(--paper-desk)` | 沿用场景投影变量，随烤图联合核对 |
| 深底 | [home/pastworks.css:46](discprobe/web/home/pastworks.css#L46) | `:root[data-theme="dark"] :is(.pw-paper, .pw-focus)` | `--rule: rgb(34 35 31 / .22)` | 局部叠层或渐变，按用途核对 |
| 阴影 | [home/pastworks.css:48](discprobe/web/home/pastworks.css#L48) | `.pw-heading` | `box-shadow: 0 4px 0 -3.25px var(--ink-3)` | 核对所属平面和光向，再归入纸面或场景投影 |
| 字体 | [home/pastworks.css:49](discprobe/web/home/pastworks.css#L49) | `.pw-count` | `font: 13px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/pastworks.css:54](discprobe/web/home/pastworks.css#L54) | `.pw-sort button` | `font: 600 15px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/pastworks.css:60](discprobe/web/home/pastworks.css#L60) | `.pw-cell` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/pastworks.css:60](discprobe/web/home/pastworks.css#L60) | `.pw-cell` | `font: 500 16px / 1.4 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 阴影 | [home/pastworks.css:62](discprobe/web/home/pastworks.css#L62) | `.pw-envelope` | `filter: drop-shadow(calc(-3 * var(--mm, 2.4px)) calc(1.7 * var(--mm, 2.4px)) calc(1.5 * var(--mm, 2.4px)) var(--glass-ink))` | 沿用场景投影变量，随烤图联合核对 |
| 圆角 | [home/pastworks.css:69](discprobe/web/home/pastworks.css#L69) | `.pw-disc` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 阴影 | [home/pastworks.css:70](discprobe/web/home/pastworks.css#L70) | `.pw-disc` | `filter: drop-shadow(calc(-2 * var(--mm, 2.4px)) calc(1.2 * var(--mm, 2.4px)) calc(1 * var(--mm, 2.4px)) var(--glass-ink))` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/pastworks.css:73](discprobe/web/home/pastworks.css#L73) | `.pw-cell:hover .pw-envelope, .pw-cell:focus-visible .pw-envelope` | `filter: drop-shadow(calc(-4.6 * var(--mm, 2.4px)) calc(2.7 * var(--mm, 2.4px)) calc(2.6 * var(--mm, 2.4px)) var(--glass-ink))` | 沿用场景投影变量，随烤图联合核对 |
| 字体 | [home/pastworks.css:80](discprobe/web/home/pastworks.css#L80) | `.pw-no` | `font: 400 12px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/pastworks.css:82](discprobe/web/home/pastworks.css#L82) | `.pw-cell time` | `font: 12px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/pastworks.css:93](discprobe/web/home/pastworks.css#L93) | `.pw-stamp` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/pastworks.css:94](discprobe/web/home/pastworks.css#L94) | `.pw-stamp` | `font: 800 clamp(11px, 1vw, 14px) / 1.3 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 深底 | [home/pastworks.css:96](discprobe/web/home/pastworks.css#L96) | `:root[data-theme="dark"] .pw-stamp` | `background: rgb(0 0 0 / .25)` | 局部叠层或渐变，按用途核对 |
| 字体 | [home/pastworks.css:103](discprobe/web/home/pastworks.css#L103) | `.pw-search input` | `font: 16px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/pastworks.css:107](discprobe/web/home/pastworks.css#L107) | `.pw-filter button` | `font: 600 14px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/pastworks.css:108](discprobe/web/home/pastworks.css#L108) | `.pw-filter button small` | `font: 12px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/pastworks.css:112](discprobe/web/home/pastworks.css#L112) | `.pw-import` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/pastworks.css:112](discprobe/web/home/pastworks.css#L112) | `.pw-import` | `font: 700 15px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/pastworks.css:117](discprobe/web/home/pastworks.css#L117) | `.pw-link` | `font: 700 15px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/pastworks.css:123](discprobe/web/home/pastworks.css#L123) | `.pw-rename` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/pastworks.css:125](discprobe/web/home/pastworks.css#L125) | `.pw-rename-input` | `border-radius: 0` | 保留直角，用于明确取消圆角的状态 |
| 字体 | [home/pastworks.css:126](discprobe/web/home/pastworks.css#L126) | `.pw-rename-input` | `font: 800 clamp(22px, 2.3vw, 32px) / 1.25 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/pastworks.css:131](discprobe/web/home/pastworks.css#L131) | `.pw-act` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/pastworks.css:132](discprobe/web/home/pastworks.css#L132) | `.pw-act` | `font: 600 14px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/pastworks.css:141](discprobe/web/home/pastworks.css#L141) | `.pw-fail textarea` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/pastworks.css:142](discprobe/web/home/pastworks.css#L142) | `.pw-fail textarea` | `font: 16px / 1.5 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 深底 | [home/pastworks.css:143](discprobe/web/home/pastworks.css#L143) | `:root[data-theme="dark"] .pw-fail textarea` | `background: rgb(0 0 0 / .25)` | 局部叠层或渐变，按用途核对 |
| 字体 | [home/pastworks.css:148](discprobe/web/home/pastworks.css#L148) | `.pw-mono` | `font-family: var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/pastworks.css:157](discprobe/web/home/pastworks.css#L157) | `.pw-d-log time` | `font: 12.5px / 1.9 var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/pastworks.css:161](discprobe/web/home/pastworks.css#L161) | `.pw-drop` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 深底 | [home/pastworks.css:162](discprobe/web/home/pastworks.css#L162) | `:root[data-theme="dark"] .pw-drop` | `background: rgb(10 17 20 / .72)` | 局部叠层或渐变，按用途核对 |
| 字体 | [home/pastworks.css:163](discprobe/web/home/pastworks.css#L163) | `.pw-drop p` | `font: 800 clamp(20px, 2.4vw, 30px) var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/pastworks.css:178](discprobe/web/home/pastworks.css#L178) | `.pw-glass` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/pastworks.css:178](discprobe/web/home/pastworks.css#L178) | `.pw-glass` | `box-shadow: var(--glass-edge), var(--glass-desk)` | 沿用场景投影变量，随烤图联合核对 |
| 字体 | [home/pastworks.css:179](discprobe/web/home/pastworks.css#L179) | `.pw-glass` | `font: 700 17px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/pastworks.css:184](discprobe/web/home/pastworks.css#L184) | `.pw-status` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/pastworks.css:185](discprobe/web/home/pastworks.css#L185) | `.pw-status` | `font: 600 16px / 1.5 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 阴影 | [home/pastworks.css:185](discprobe/web/home/pastworks.css#L185) | `.pw-status` | `box-shadow: var(--paper-desk)` | 沿用场景投影变量，随烤图联合核对 |
| 字体 | [home/photocal-preview.html:11](discprobe/web/home/photocal-preview.html#L11) | `@font-face` | `font-family: "Archivo"` | 字形注册；按字体取舍表复核 |
| 深底 | [home/photocal-preview.html:14](discprobe/web/home/photocal-preview.html#L14) | `:root` | `--ink: #1d1b18` | 核对是否场景或专用底，再决定映射 |
| 阴影 | [home/photocal-preview.html:26](discprobe/web/home/photocal-preview.html#L26) | `:root` | `--glass-desk: calc(-44 * var(--mm)) calc(24 * var(--mm)) calc(10 * var(--mm)) var(--glass-ink)` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/photocal-preview.html:27](discprobe/web/home/photocal-preview.html#L27) | `:root` | `--glass-drive: calc(-4 * var(--mm)) calc(2.2 * var(--mm)) calc(2.4 * var(--mm)) var(--glass-ink)` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/photocal-preview.html:28](discprobe/web/home/photocal-preview.html#L28) | `:root` | `--glass-desk-drop: drop-shadow(calc(-44 * var(--mm)) calc(24 * var(--mm)) calc(3.5 * var(--mm)) var(--glass-ink))` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/photocal-preview.html:29](discprobe/web/home/photocal-preview.html#L29) | `:root` | `--glass-drive-drop: drop-shadow(calc(-4 * var(--mm)) calc(2.2 * var(--mm)) calc(1.2 * var(--mm)) var(--glass-ink))` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/photocal-preview.html:30](discprobe/web/home/photocal-preview.html#L30) | `:root` | `--glass-edge: 0 0 0 transparent` | 状态描边或局部光效，先核对用途 |
| 阴影 | [home/photocal-preview.html:30](discprobe/web/home/photocal-preview.html#L30) | `:root` | `--glass-edge-drop: drop-shadow(0 0 0 transparent)` | 核对所属平面和光向，再归入纸面或场景投影 |
| 阴影 | [home/photocal-preview.html:32](discprobe/web/home/photocal-preview.html#L32) | `:root` | `--paper-desk: calc(-3 * var(--mm)) calc(1.7 * var(--mm)) calc(3 * var(--mm)) var(--glass-ink)` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/photocal-preview.html:33](discprobe/web/home/photocal-preview.html#L33) | `:root` | `--envelope-desk-drop: drop-shadow(calc(-4 * var(--mm)) calc(2.2 * var(--mm)) calc(1.6 * var(--mm)) var(--glass-ink))` | 沿用场景投影变量，随烤图联合核对 |
| 字体 | [home/photocal-preview.html:39](discprobe/web/home/photocal-preview.html#L39) | `:root` | `--font: "Archivo", system-ui, "Microsoft YaHei UI", "PingFang SC", sans-serif` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/photocal-preview.html:40](discprobe/web/home/photocal-preview.html#L40) | `:root` | `--mono: ui-monospace, "Cascadia Mono", Consolas, monospace` | 数据用 `--font-data` 或原有 `--mono` |
| 深底 | [home/photocal-preview.html:51](discprobe/web/home/photocal-preview.html#L51) | `:root[data-theme="dark"]` | `--paper: #0a1114` | 已是深青色板，保留 |
| 深底 | [home/photocal-preview.html:51](discprobe/web/home/photocal-preview.html#L51) | `:root[data-theme="dark"]` | `--paper-2: #121a1e` | 已是深青色板，保留 |
| 深底 | [home/photocal-preview.html:52](discprobe/web/home/photocal-preview.html#L52) | `:root[data-theme="dark"]` | `--rule: #202d33` | 核对是否场景或专用底，再决定映射 |
| 阴影 | [home/photocal-preview.html:55](discprobe/web/home/photocal-preview.html#L55) | `:root[data-theme="dark"]` | `--glass-edge: inset -1px 1px 0 rgb(255 255 255 / .1)` | 状态描边或局部光效，先核对用途 |
| 阴影 | [home/photocal-preview.html:55](discprobe/web/home/photocal-preview.html#L55) | `:root[data-theme="dark"]` | `--glass-edge-drop: drop-shadow(1px -1px 0 rgb(255 255 255 / .12))` | 核对所属平面和光向，再归入纸面或场景投影 |
| 字体 | [home/photocal-preview.html:62](discprobe/web/home/photocal-preview.html#L62) | `body` | `font: 16px/1.5 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/photocal-preview.html:65](discprobe/web/home/photocal-preview.html#L65) | `.preview-tools button` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/photocal-preview.html:65](discprobe/web/home/photocal-preview.html#L65) | `.preview-tools button` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/photocal-preview.html:68](discprobe/web/home/photocal-preview.html#L68) | `.preview-result` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/photocal-preview.html:68](discprobe/web/home/photocal-preview.html#L68) | `.preview-result` | `box-shadow: var(--glass-desk, none)` | 沿用场景投影变量，随烤图联合核对 |
| 字体 | [home/photocal.css:2](discprobe/web/home/photocal.css#L2) | `.pc-page` | `font: 400 16px/1.5 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/photocal.css:7](discprobe/web/home/photocal.css#L7) | `:is(.pc-page,.pc-embedded-paper) :is(button, input)` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/photocal.css:16](discprobe/web/home/photocal.css#L16) | `.pc-button` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/photocal.css:16](discprobe/web/home/photocal.css#L16) | `.pc-button` | `box-shadow: var(--glass-desk, none)` | 沿用场景投影变量，随烤图联合核对 |
| 圆角 | [home/photocal.css:31](discprobe/web/home/photocal.css#L31) | `.pc-viewport` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/photocal.css:38](discprobe/web/home/photocal.css#L38) | `.pc-float` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/photocal.css:38](discprobe/web/home/photocal.css#L38) | `.pc-float` | `box-shadow: var(--glass-desk, none)` | 沿用场景投影变量，随烤图联合核对 |
| 字体 | [home/photocal.css:39](discprobe/web/home/photocal.css#L39) | `.pc-photo-name` | `font: 13px/18px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 阴影 | [home/photocal.css:42](discprobe/web/home/photocal.css#L42) | `.pc-toolbar .pc-button` | `box-shadow: none` | 保留主动清零 |
| 字体 | [home/photocal.css:45](discprobe/web/home/photocal.css#L45) | `.pc-zoom` | `font: 14px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/photocal.css:55](discprobe/web/home/photocal.css#L55) | `.pc-scale-label` | `font: 11px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/photocal.css:58](discprobe/web/home/photocal.css#L58) | `.pc-drag-label` | `font: 13px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 阴影 | [home/photocal.css:61](discprobe/web/home/photocal.css#L61) | `.pc-paper` | `box-shadow: var(--paper-desk, none)` | 沿用场景投影变量，随烤图联合核对 |
| 字体 | [home/photocal.css:71](discprobe/web/home/photocal.css#L71) | `.pc-range text` | `font: 11px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 阴影 | [home/photocal.css:75](discprobe/web/home/photocal.css#L75) | `.pc-button.pc-skip` | `box-shadow: none` | 保留主动清零 |
| 阴影 | [home/photocal.css:77](discprobe/web/home/photocal.css#L77) | `.pc-paper button` | `box-shadow: none` | 保留主动清零 |
| 字体 | [home/photocal.css:92](discprobe/web/home/photocal.css#L92) | `.pc-shoot-diagram text` | `font: 12px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/photocal.css:102](discprobe/web/home/photocal.css#L102) | `.pc-phone-block a` | `font: 12px/1.5 var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/photocal.css:104](discprobe/web/home/photocal.css#L104) | `.pc-qr` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/photocal.css:110](discprobe/web/home/photocal.css#L110) | `.pc-photo-count` | `font: 13px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/photocal.css:114](discprobe/web/home/photocal.css#L114) | `.pc-thumb img` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/photocal.css:119](discprobe/web/home/photocal.css#L119) | `.pc-thumb-badge` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 字体 | [home/photocal.css:120](discprobe/web/home/photocal.css#L120) | `.pc-thumb-badge` | `font: 700 13px/1 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 阴影 | [home/photocal.css:120](discprobe/web/home/photocal.css#L120) | `.pc-thumb-badge` | `box-shadow: 0 0 0 2px var(--cal-paper, #ebe7e0)` | 状态描边或局部光效，先核对用途 |
| 阴影 | [home/photocal.css:129](discprobe/web/home/photocal.css#L129) | `.pc-thumb-add` | `box-shadow: none` | 保留主动清零 |
| 圆角 | [home/photocal.css:133](discprobe/web/home/photocal.css#L133) | `.pc-stamp` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/photocal.css:136](discprobe/web/home/photocal.css#L136) | `.pc-summary dd` | `font: 16px/1.5 var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/photocal.css:144](discprobe/web/home/photocal.css#L144) | `.pc-radius-editor input` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/photocal.css:144](discprobe/web/home/photocal.css#L144) | `.pc-radius-editor input` | `font: 14px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/photocal.css:150](discprobe/web/home/photocal.css#L150) | `.pc-message` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/photocal.css:150](discprobe/web/home/photocal.css#L150) | `.pc-message` | `box-shadow: var(--glass-desk, none)` | 沿用场景投影变量，随烤图联合核对 |
| 圆角 | [home/photocal.css:153](discprobe/web/home/photocal.css#L153) | `.pc-loupe` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [home/photocal.css:154](discprobe/web/home/photocal.css#L154) | `.pc-loupe canvas` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [home/photocal.css:155](discprobe/web/home/photocal.css#L155) | `.pc-loupe > span` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/photocal.css:155](discprobe/web/home/photocal.css#L155) | `.pc-loupe > span` | `font: 12px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/photocal.css:159](discprobe/web/home/photocal.css#L159) | `.pc-is-focus .pc-viewport` | `border-radius: 0` | 保留直角，用于明确取消圆角的状态 |
| 圆角 | [home/photocal.css:162](discprobe/web/home/photocal.css#L162) | `.pc-shortcuts kbd` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/photocal.css:162](discprobe/web/home/photocal.css#L162) | `.pc-shortcuts kbd` | `font: inherit` | 保留继承或重置 |
| 阴影 | [home/photocal.css:163](discprobe/web/home/photocal.css#L163) | `.pc-shortcuts .pc-button` | `box-shadow: none` | 保留主动清零 |
| 字体 | [home/photocal.css:165](discprobe/web/home/photocal.css#L165) | `.pc-minimap output` | `font: 13px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 阴影 | [home/photocal.css:200](discprobe/web/home/photocal.css#L200) | `.pc-embedded-paper .pc-paper` | `box-shadow: none` | 保留主动清零 |
| 字体 | [home/photocal.css:225](discprobe/web/home/photocal.css#L225) | `.pc-slider-controls output` | `font: 1em var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/photocal.css:238](discprobe/web/home/photocal.css#L238) | `.pc-address select` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/photocal.css:238](discprobe/web/home/photocal.css#L238) | `.pc-address select` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/photocal.css:249](discprobe/web/home/photocal.css#L249) | `.pc-disc-id input` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/photocal.css:249](discprobe/web/home/photocal.css#L249) | `.pc-disc-id input` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/photocal.css:261](discprobe/web/home/photocal.css#L261) | `.pc-photo-name` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/photocal.css:261](discprobe/web/home/photocal.css#L261) | `.pc-photo-name` | `box-shadow: none` | 保留主动清零 |
| 圆角 | [home/photocal.css:276](discprobe/web/home/photocal.css#L276) | `.pc-paper :is(select, input:not([type="range"]))` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/photocal.css:284](discprobe/web/home/photocal.css#L284) | `.pc-progress` | `font: 13px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/photocal.css:286](discprobe/web/home/photocal.css#L286) | `.pc-dots i` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 字体 | [home/photocal.css:316](discprobe/web/home/photocal.css#L316) | `.pc-read-text` | `font: 13px var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 阴影 | [home/photocal.css:320](discprobe/web/home/photocal.css#L320) | `.pc-page .pc-float, .pc-page .pc-toolbar .pc-button` | `box-shadow: none` | 保留主动清零 |
| 字体 | [home/photocal.css:339](discprobe/web/home/photocal.css#L339) | `.pc-guided-arrow-label` | `font: 700 16px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/presetio.css:5](discprobe/web/home/presetio.css#L5) | `.presetio` | `font: 30px / 1.5 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 深底 | [home/presetio.css:24](discprobe/web/home/presetio.css#L24) | `:root[data-theme="dark"] .presetio [data-layer="doc_paper"], :root[data-theme="dark"] .presetio[data-compact="true"] .presetio-document` | `--rule: rgb(34 35 31 / .22)` | 局部叠层或渐变，按用途核对 |
| 深底 | [home/presetio.css:24](discprobe/web/home/presetio.css#L24) | `:root[data-theme="dark"] .presetio [data-layer="doc_paper"], :root[data-theme="dark"] .presetio[data-compact="true"] .presetio-document` | `--rule-strong: rgb(34 35 31 / .45)` | 局部叠层或渐变，按用途核对 |
| 字体 | [home/presetio.css:25](discprobe/web/home/presetio.css#L25) | `.presetio button` | `font: 600 30px / 1.35 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/presetio.css:26](discprobe/web/home/presetio.css#L26) | `.presetio button` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/presetio.css:34](discprobe/web/home/presetio.css#L34) | `.presetio .presetio-close, .presetio-title` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/presetio.css:35](discprobe/web/home/presetio.css#L35) | `.presetio .presetio-close, .presetio-title` | `font: 600 15px / 1.6 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 阴影 | [home/presetio.css:35](discprobe/web/home/presetio.css#L35) | `.presetio .presetio-close, .presetio-title` | `box-shadow: var(--glass-edge), var(--glass-desk)` | 沿用场景投影变量，随烤图联合核对 |
| 阴影 | [home/presetio.css:41](discprobe/web/home/presetio.css#L41) | `.presetio-writing button` | `box-shadow: none` | 保留主动清零 |
| 圆角 | [home/presetio.css:47](discprobe/web/home/presetio.css#L47) | `.presetio-knob` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [home/presetio.css:49](discprobe/web/home/presetio.css#L49) | `.presetio-led` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 阴影 | [home/presetio.css:50](discprobe/web/home/presetio.css#L50) | `.presetio-led` | `box-shadow: 0 0 10px 4px rgb(125 255 106 / .65), 0 0 24px 10px rgb(125 255 106 / .25)` | 状态描边或局部光效，先核对用途 |
| 圆角 | [home/presetio.css:55](discprobe/web/home/presetio.css#L55) | `.presetio-drop` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/presetio.css:59](discprobe/web/home/presetio.css#L59) | `.presetio-pick` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/presetio.css:60](discprobe/web/home/presetio.css#L60) | `.presetio-pick` | `font: 600 30px / 1.35 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [home/presetio.css:66](discprobe/web/home/presetio.css#L66) | `.presetio select` | `font: 600 30px / 1.35 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/presetio.css:67](discprobe/web/home/presetio.css#L67) | `.presetio select` | `border-radius: 0` | 保留直角，用于明确取消圆角的状态 |
| 字体 | [home/presetio.css:75](discprobe/web/home/presetio.css#L75) | `.presetio .presetio-data` | `font: 24px / 1.6 var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/presetio.css:89](discprobe/web/home/presetio.css#L89) | `.presetio-fields input` | `font: 26px / 1.35 var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/presetio.css:90](discprobe/web/home/presetio.css#L90) | `.presetio-fields input` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/presetio.css:91](discprobe/web/home/presetio.css#L91) | `.presetio-fields input[name="displayName"]` | `font-family: var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 阴影 | [home/presetio.css:101](discprobe/web/home/presetio.css#L101) | `.presetio[data-compact="true"] .presetio-scene` | `box-shadow: var(--paper-desk)` | 沿用场景投影变量，随烤图联合核对 |
| 深底 | [home/presetio.css:103](discprobe/web/home/presetio.css#L103) | `:root[data-theme="dark"] .presetio[data-compact="true"] .presetio-paper` | `--rule-strong: rgb(34 35 31 / .45)` | 局部叠层或渐变，按用途核对 |
| 圆角 | [home/presetio.css:110](discprobe/web/home/presetio.css#L110) | `.presetio[data-compact="true"] .presetio-tabs button` | `border-radius: 0` | 保留直角，用于明确取消圆角的状态 |
| 阴影 | [home/presetio.css:111](discprobe/web/home/presetio.css#L111) | `.presetio[data-compact="true"] .presetio-tabs [aria-selected="true"]` | `box-shadow: inset 0 -2px var(--ink)` | 状态描边或局部光效，先核对用途 |
| 阴影 | [home/presetio.css:114](discprobe/web/home/presetio.css#L114) | `.presetio[data-compact="true"] .presetio-title` | `box-shadow: none` | 保留主动清零 |
| 阴影 | [home/presetio.css:138](discprobe/web/home/presetio.css#L138) | `.presetio:not([data-compact="true"]) .presetio-title` | `box-shadow: none` | 保留主动清零 |
| 圆角 | [home/preview.css:22](discprobe/web/home/preview.css#L22) | `.pv-list li::before` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [home/preview.css:23](discprobe/web/home/preview.css#L23) | `.pv-list li[data-s="good"]::before` | `border-radius: 0` | 保留直角，用于明确取消圆角的状态 |
| 字体 | [home/preview.css:28](discprobe/web/home/preview.css#L28) | `.pv-file .mono, .pv-more .mono, .pv-ctl output` | `font-family: var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [home/preview.css:38](discprobe/web/home/preview.css#L38) | `.pv-bar` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/preview.css:44](discprobe/web/home/preview.css#L44) | `.pv-sun` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [home/preview.css:56](discprobe/web/home/preview.css#L56) | `.pv-phone` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 深底 | [home/preview.css:57](discprobe/web/home/preview.css#L57) | `.pv-phone` | `background: #263331` | 核对是否场景或专用底，再决定映射 |
| 字体 | [home/preview.css:82](discprobe/web/home/preview.css#L82) | `.pv-backing select` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/preview.css:82](discprobe/web/home/preview.css#L82) | `.pv-backing select` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [home/shelf.css:33](discprobe/web/home/shelf.css#L33) | `.shelf-list` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 阴影 | [home/shelf.css:49](discprobe/web/home/shelf.css#L49) | `.shelf-batch[aria-current="true"]` | `box-shadow: inset 0 0 0 2px var(--copper)` | 状态描边或局部光效，先核对用途 |
| 字体 | [home/shelf.css:79](discprobe/web/home/shelf.css#L79) | `.batch-copy .mid, .batch-source` | `font: 14px/1.5 var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/shelf.css:91](discprobe/web/home/shelf.css#L91) | `.library-more .batch-sectors` | `font-family: var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 字体 | [home/shelf.css:98](discprobe/web/home/shelf.css#L98) | `.batch-rename input` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/shelf.css:98](discprobe/web/home/shelf.css#L98) | `.batch-rename input` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 深底 | [home/terminal.css:3](discprobe/web/home/terminal.css#L3) | `.term` | `--term-bg: #0c0c0c` | 终端材质和 shell 配色，保留待定 |
| 深底 | [home/terminal.css:5](discprobe/web/home/terminal.css#L5) | `.term[data-shell="win"]` | `--term-bg: #012456` | 终端材质和 shell 配色，保留待定 |
| 圆角 | [home/terminal.css:7](discprobe/web/home/terminal.css#L7) | `.term-bezel` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 深底 | [home/terminal.css:8](discprobe/web/home/terminal.css#L8) | `.term-bezel` | `background: #1b1c1d` | 终端材质和 shell 配色，保留待定 |
| 阴影 | [home/terminal.css:8](discprobe/web/home/terminal.css#L8) | `.term-bezel` | `box-shadow: 0 24px 60px rgba(0, 0, 0, .35), 0 0 0 1px rgba(255, 255, 255, .06) inset` | `var(--shadow-terminal)`，暂沿用外壳投影和内侧高光 |
| 字体 | [home/terminal.css:9](discprobe/web/home/terminal.css#L9) | `.term-bar` | `font: 600 13px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/terminal.css:13](discprobe/web/home/terminal.css#L13) | `.term-close` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/terminal.css:13](discprobe/web/home/terminal.css#L13) | `.term-close` | `font: 600 13px var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [home/terminal.css:16](discprobe/web/home/terminal.css#L16) | `.term-screen` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [home/terminal.css:17](discprobe/web/home/terminal.css#L17) | `.term-screen` | `font: 15px / 1.45 "Cascadia Mono", Consolas, ui-monospace, monospace` | `--font-terminal`，保持终端等宽字体优先级 |
| 字体 | [home/terminal.css:27](discprobe/web/home/terminal.css#L27) | `.term-in` | `font: inherit` | 保留继承或重置 |
| 圆角 | [home/terminal.css:29](discprobe/web/home/terminal.css#L29) | `.term-fx` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 深底 | [home/terminal.css:31](discprobe/web/home/terminal.css#L31) | `.term.real .term-fx` | `background: linear-gradient(103deg, transparent 31.7%, rgba(255, 255, 255, .07) 31.8% 31.95%, transparent 32.1%), linear-gradient(77deg, transparent 63.2%, rgba(255, 255, 255, .05) 63.3% 63.4%, transparent 63.55%), linear-gradient(168deg, transparent 54%, rgba(255, 255, 255, .045) 54.08% 54.16%, transparent 54.3%), repeating-linear-gradient(0deg, rgba(0, 0, 0, .22) 0 1px, transparent 1px 3px), repeating-linear-gradient(90deg, rgba(255, 0, 0, .025) 0 1px, rgba(0, 255, 0, .025) 1px 2px, rgba(0, 0, 255, .025) 2px 3px), radial-gradient(ellipse at center, transparent 58%, rgba(0, 0, 0, .45) 100%)` | 终端材质和 shell 配色，保留待定 |
| 阴影 | [home/terminal.css:38](discprobe/web/home/terminal.css#L38) | `.term.real .term-screen` | `text-shadow: 0 0 .3em color-mix(in srgb, var(--term-fg) 45%, transparent)` | 状态描边或局部光效，先核对用途 |
| 字体 | [phone/index.html:12](discprobe/web/phone/index.html#L12) | `@font-face` | `font-family: "Archivo"` | 字形注册；按字体取舍表复核 |
| 深底 | [phone/index.html:13](discprobe/web/phone/index.html#L13) | `:root` | `--ink: #1a1a18` | 核对是否场景或专用底，再决定映射 |
| 字体 | [phone/index.html:16](discprobe/web/phone/index.html#L16) | `:root` | `--font: Archivo, "PingFang SC", "Hiragino Sans GB", "Noto Sans SC", "Microsoft YaHei", system-ui, sans-serif` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [phone/index.html:17](discprobe/web/phone/index.html#L17) | `:root` | `font: 16px/1.5 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 深底 | [phone/index.html:19](discprobe/web/phone/index.html#L19) | `:root` | `--paper: #0a1114` | 已是深青色板，保留 |
| 深底 | [phone/index.html:19](discprobe/web/phone/index.html#L19) | `:root` | `--paper-2: #121a1e` | 已是深青色板，保留 |
| 深底 | [phone/index.html:19](discprobe/web/phone/index.html#L19) | `:root` | `--rule: #202d33` | 核对是否场景或专用底，再决定映射 |
| 圆角 | [phone/index.html:38](discprobe/web/phone/index.html#L38) | `.link::before` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 阴影 | [phone/index.html:39](discprobe/web/phone/index.html#L39) | `.link[data-state="wait"]::before` | `box-shadow: inset 0 0 0 1.5px var(--faint)` | 状态描边或局部光效，先核对用途 |
| 阴影 | [phone/index.html:41](discprobe/web/phone/index.html#L41) | `.link[data-state="bad"]::before` | `box-shadow: inset 0 0 0 1.5px var(--warn)` | 状态描边或局部光效，先核对用途 |
| 字体 | [phone/index.html:45](discprobe/web/phone/index.html#L45) | `.run code` | `font: 13px/1.4 ui-monospace, "Cascadia Mono", Consolas, monospace` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [phone/index.html:53](discprobe/web/phone/index.html#L53) | `.finder` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 深底 | [phone/index.html:54](discprobe/web/phone/index.html#L54) | `.finder` | `background: radial-gradient(110% 90% at 26% 12%, #57514a 0%, #37332f 42%, #1f1d1b 100%)` | 局部叠层或渐变，按用途核对 |
| 圆角 | [phone/index.html:56](discprobe/web/phone/index.html#L56) | `.finder .guide` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [phone/index.html:57](discprobe/web/phone/index.html#L57) | `.finder .disc` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 阴影 | [phone/index.html:58](discprobe/web/phone/index.html#L58) | `.finder .disc` | `box-shadow: 0 10px 22px rgba(0, 0, 0, .5)` | 核对所属平面和光向，再归入纸面或场景投影 |
| 深底 | [phone/index.html:59](discprobe/web/phone/index.html#L59) | `.finder .disc` | `background: radial-gradient(circle, rgba(255,255,255,.18) 0%, rgba(255,255,255,0) 40%, rgba(20,16,40,.10) 100%), conic-gradient(from 28deg, #c9c2d2 0%, #e7dbf0 6%, #a9cdea 11%, #b7e2c6 15%, #efe2a6 19%, #ecb9c6 24%, #cbc4d4 31%, #b6afc0 44%, #c9c2d2 52%, #d9d2e2 57%, #a6c3ec 62%, #bfe5cf 66%, #f1dfae 70%, #e7b8cf 75%, #c9c2d2 83%, #bdb6c7 92%, #c9c2d2 100%)` | 局部叠层或渐变，按用途核对 |
| 圆角 | [phone/index.html:63](discprobe/web/phone/index.html#L63) | `.finder .hub` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 阴影 | [phone/index.html:64](discprobe/web/phone/index.html#L64) | `.finder .hub` | `box-shadow: inset 0 0 0 9px rgba(255, 255, 255, .08)` | 状态描边或局部光效，先核对用途 |
| 圆角 | [phone/index.html:72](discprobe/web/phone/index.html#L72) | `.finder .chip` | `border-radius: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [phone/index.html:83](discprobe/web/phone/index.html#L83) | `.pick.gallery` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [phone/index.html:86](discprobe/web/phone/index.html#L86) | `.pick.shutter` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [phone/index.html:87](discprobe/web/phone/index.html#L87) | `.pick.shutter::after` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 字体 | [phone/index.html:107](discprobe/web/phone/index.html#L107) | `.diagram text` | `font-family: inherit` | 保留继承或重置 |
| 圆角 | [phone/index.html:119](discprobe/web/phone/index.html#L119) | `.photo-list .thumb` | `border-radius: 2px` | `var(--radius)`（2px）；独立形状须核对 |
| 深底 | [phone/index.html:119](discprobe/web/phone/index.html#L119) | `.photo-list .thumb` | `background: #37332f` | 核对是否场景或专用底，再决定映射 |
| 字体 | [phone/index.html:129](discprobe/web/phone/index.html#L129) | `button` | `font: inherit` | 保留继承或重置 |
| 圆角 | [phone/index.html:129](discprobe/web/phone/index.html#L129) | `button` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 深底 | [tokens.css:6](discprobe/web/tokens.css#L6) | `:root` | `--bg: #0e1317` | 第二层评估切至深青色板 |
| 深底 | [tokens.css:7](discprobe/web/tokens.css#L7) | `:root` | `--panel: #141b20` | 第二层评估切至深青色板 |
| 深底 | [tokens.css:8](discprobe/web/tokens.css#L8) | `:root` | `--rail: #11181d` | 第二层评估切至深青色板 |
| 深底 | [tokens.css:9](discprobe/web/tokens.css#L9) | `:root` | `--raised: #1b242b` | 第二层评估切至深青色板 |
| 深底 | [tokens.css:10](discprobe/web/tokens.css#L10) | `:root` | `--input: #10161a` | 第二层评估切至深青色板 |
| 深底 | [tokens.css:12](discprobe/web/tokens.css#L12) | `:root` | `--line: #26323b` | 第二层评估切至深青色板 |
| 深底 | [tokens.css:33](discprobe/web/tokens.css#L33) | `:root` | `--error-ground: #2a1a1d` | 第二层评估切至深青色板 |
| 字体 | [tokens.css:37](discprobe/web/tokens.css#L37) | `:root` | `--font: system-ui, -apple-system, "Segoe UI", "Microsoft YaHei UI", "PingFang SC", "Noto Sans CJK SC", sans-serif` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [tokens.css:38](discprobe/web/tokens.css#L38) | `:root` | `--mono: ui-monospace, "Cascadia Mono", Consolas, monospace` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [tokens.css:45](discprobe/web/tokens.css#L45) | `:root` | `--r-control: 8px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [tokens.css:46](discprobe/web/tokens.css#L46) | `:root` | `--r-card: 12px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [trial.css:2](discprobe/web/trial.css#L2) | `@font-face` | `font-family: "Archivo"` | 字形注册；按字体取舍表复核 |
| 字体 | [trial.css:3](discprobe/web/trial.css#L3) | `@font-face` | `font-family: "Mona Sans"` | 字形注册；按字体取舍表复核 |
| 字体 | [trial.css:4](discprobe/web/trial.css#L4) | `@font-face` | `font-family: "Smiley Sans"` | 字形注册；按字体取舍表复核 |
| 圆角 | [trial.css:7](discprobe/web/trial.css#L7) | `:root` | `--r-control: 3px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [trial.css:7](discprobe/web/trial.css#L7) | `:root` | `--r-card: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [trial.css:8](discprobe/web/trial.css#L8) | `.bar, .bar-fill` | `border-radius: 0` | 保留直角，用于明确取消圆角的状态 |
| 圆角 | [trial.css:9](discprobe/web/trial.css#L9) | `.kbd` | `border-radius: 2px` | `var(--radius)`（2px）；独立形状须核对 |
| 字体 | [trial.css:12](discprobe/web/trial.css#L12) | `:root[data-face="archivo"]` | `--font-latin: "Archivo"` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [trial.css:12](discprobe/web/trial.css#L12) | `:root[data-face="archivo"]` | `--font: "Archivo", system-ui, "Microsoft YaHei UI", "PingFang SC", sans-serif` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [trial.css:13](discprobe/web/trial.css#L13) | `:root[data-face="mona"]` | `--font-latin: "Mona Sans"` | 待定，标题试验退回共享标题栈 |
| 字体 | [trial.css:13](discprobe/web/trial.css#L13) | `:root[data-face="mona"]` | `--font: "Mona Sans", system-ui, "Microsoft YaHei UI", "PingFang SC", sans-serif` | 待定，标题试验退回共享标题栈 |
| 字体 | [trial.css:14](discprobe/web/trial.css#L14) | `:root[data-face="system"]` | `--font-latin: system-ui` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 字体 | [trial.css:17](discprobe/web/trial.css#L17) | `:root[data-cjk-title="smiley"] .page-title, :root[data-cjk-title="smiley"] .sheet h2, :root[data-cjk-title="smiley"] .disc-name` | `font-family: var(--font-latin), "Smiley Sans", sans-serif` | 待定，标题试验退回共享标题栈 |
| 深底 | [trial.css:22](discprobe/web/trial.css#L22) | `:root[data-palette="ink"]` | `--bg: #121211` | 第二层评估切至深青色板 |
| 深底 | [trial.css:22](discprobe/web/trial.css#L22) | `:root[data-palette="ink"]` | `--panel: #181816` | 第二层评估切至深青色板 |
| 深底 | [trial.css:22](discprobe/web/trial.css#L22) | `:root[data-palette="ink"]` | `--rail: #151513` | 第二层评估切至深青色板 |
| 深底 | [trial.css:22](discprobe/web/trial.css#L22) | `:root[data-palette="ink"]` | `--raised: #1f1f1c` | 第二层评估切至深青色板 |
| 深底 | [trial.css:22](discprobe/web/trial.css#L22) | `:root[data-palette="ink"]` | `--input: #141412` | 第二层评估切至深青色板 |
| 深底 | [trial.css:23](discprobe/web/trial.css#L23) | `:root[data-palette="ink"]` | `--line: #2a2a26` | 第二层评估切至深青色板 |
| 深底 | [trial.css:23](discprobe/web/trial.css#L23) | `:root[data-palette="ink"]` | `--line-strong: #3a3a35` | 第二层评估切至深青色板 |
| 深底 | [trial.css:26](discprobe/web/trial.css#L26) | `:root[data-palette="ink"]` | `--error-ground: #2a1916` | 第二层评估切至深青色板 |
| 深底 | [trial.css:28](discprobe/web/trial.css#L28) | `:root[data-palette="ink"] ::selection` | `background: #3a3a35` | 第二层评估切至深青色板 |
| 深底 | [trial.css:32](discprobe/web/trial.css#L32) | `:root[data-palette="laser"]` | `--bg: #121211` | 第二层评估切至深青色板 |
| 深底 | [trial.css:32](discprobe/web/trial.css#L32) | `:root[data-palette="laser"]` | `--panel: #181816` | 第二层评估切至深青色板 |
| 深底 | [trial.css:32](discprobe/web/trial.css#L32) | `:root[data-palette="laser"]` | `--rail: #151513` | 第二层评估切至深青色板 |
| 深底 | [trial.css:32](discprobe/web/trial.css#L32) | `:root[data-palette="laser"]` | `--raised: #1f1f1c` | 第二层评估切至深青色板 |
| 深底 | [trial.css:32](discprobe/web/trial.css#L32) | `:root[data-palette="laser"]` | `--input: #141412` | 第二层评估切至深青色板 |
| 深底 | [trial.css:33](discprobe/web/trial.css#L33) | `:root[data-palette="laser"]` | `--line: #2a2a26` | 第二层评估切至深青色板 |
| 深底 | [trial.css:33](discprobe/web/trial.css#L33) | `:root[data-palette="laser"]` | `--line-strong: #3a3a35` | 第二层评估切至深青色板 |
| 深底 | [trial.css:36](discprobe/web/trial.css#L36) | `:root[data-palette="laser"]` | `--error-ground: #2c1719` | 第二层评估切至深青色板 |
| 深底 | [trial.css:41](discprobe/web/trial.css#L41) | `:root[data-palette="gold"]` | `--bg: #121211` | 第二层评估切至深青色板 |
| 深底 | [trial.css:41](discprobe/web/trial.css#L41) | `:root[data-palette="gold"]` | `--panel: #181816` | 第二层评估切至深青色板 |
| 深底 | [trial.css:41](discprobe/web/trial.css#L41) | `:root[data-palette="gold"]` | `--rail: #151513` | 第二层评估切至深青色板 |
| 深底 | [trial.css:41](discprobe/web/trial.css#L41) | `:root[data-palette="gold"]` | `--raised: #1f1f1c` | 第二层评估切至深青色板 |
| 深底 | [trial.css:41](discprobe/web/trial.css#L41) | `:root[data-palette="gold"]` | `--input: #141412` | 第二层评估切至深青色板 |
| 深底 | [trial.css:42](discprobe/web/trial.css#L42) | `:root[data-palette="gold"]` | `--line: #2a2a26` | 第二层评估切至深青色板 |
| 深底 | [trial.css:42](discprobe/web/trial.css#L42) | `:root[data-palette="gold"]` | `--line-strong: #3a3a35` | 第二层评估切至深青色板 |
| 深底 | [trial.css:45](discprobe/web/trial.css#L45) | `:root[data-palette="gold"]` | `--error-ground: #2a1916` | 第二层评估切至深青色板 |
| 字体 | [ui.css:7](discprobe/web/ui.css#L7) | `body` | `font: 400 var(--fs-body)/1.6 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [ui.css:14](discprobe/web/ui.css#L14) | `::-webkit-scrollbar-thumb` | `border-radius: 10px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [ui.css:16](discprobe/web/ui.css#L16) | `:focus-visible` | `border-radius: var(--r-control)` | 核对现有变量，第二层对齐 `--radius` |
| 字体 | [ui.css:18](discprobe/web/ui.css#L18) | `.data` | `font-family: var(--mono)` | 数据用 `--font-data` 或原有 `--mono` |
| 圆角 | [ui.css:49](discprobe/web/ui.css#L49) | `.rail-item` | `border-radius: var(--r-control)` | 核对现有变量，第二层对齐 `--radius` |
| 圆角 | [ui.css:64](discprobe/web/ui.css#L64) | `.btn` | `border-radius: var(--r-control)` | 核对现有变量，第二层对齐 `--radius` |
| 字体 | [ui.css:66](discprobe/web/ui.css#L66) | `.btn` | `font: 500 var(--fs-body)/1 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [ui.css:89](discprobe/web/ui.css#L89) | `.btn.is-loading::after` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [ui.css:105](discprobe/web/ui.css#L105) | `.input` | `border-radius: var(--r-control)` | 核对现有变量，第二层对齐 `--radius` |
| 字体 | [ui.css:106](discprobe/web/ui.css#L106) | `.input` | `font: inherit` | 保留继承或重置 |
| 阴影 | [ui.css:110](discprobe/web/ui.css#L110) | `.input:focus-visible` | `box-shadow: 0 0 0 1px var(--primary)` | 状态描边或局部光效，先核对用途 |
| 字体 | [ui.css:118](discprobe/web/ui.css#L118) | `.kbd` | `font: 500 0.75rem/1 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [ui.css:118](discprobe/web/ui.css#L118) | `.kbd` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [ui.css:121](discprobe/web/ui.css#L121) | `.panel` | `border-radius: var(--r-card)` | 核对现有变量，第二层对齐 `--radius` |
| 圆角 | [ui.css:135](discprobe/web/ui.css#L135) | `.bar` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [ui.css:136](discprobe/web/ui.css#L136) | `.bar-fill` | `border-radius: 4px` | `var(--radius)`（2px）；独立形状须核对 |
| 圆角 | [ui.css:143](discprobe/web/ui.css#L143) | `.hold` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 字体 | [ui.css:145](discprobe/web/ui.css#L145) | `.hold` | `font: 600 var(--fs-title)/1.3 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [ui.css:149](discprobe/web/ui.css#L149) | `.hold-ring` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 圆角 | [ui.css:153](discprobe/web/ui.css#L153) | `.hold::before` | `border-radius: 50%` | 圆形保留；非圆形收至 `var(--radius)`（核对宽高） |
| 字体 | [ui.css:156](discprobe/web/ui.css#L156) | `.hold small` | `font: 400 var(--fs-small)/1.4 var(--font)` | 正文用 `--font-body` 或同值 `--font`；标题走 `--font-title` |
| 圆角 | [ui.css:159](discprobe/web/ui.css#L159) | `.empty` | `border-radius: var(--r-card)` | 核对现有变量，第二层对齐 `--radius` |
| 深底 | [ui.css:161](discprobe/web/ui.css#L161) | `.skeleton` | `background: linear-gradient(90deg, var(--raised) 0%, #212c34 50%, var(--raised) 100%)` | 局部叠层或渐变，按用途核对 |
| 圆角 | [ui.css:161](discprobe/web/ui.css#L161) | `.skeleton` | `border-radius: var(--r-control)` | 核对现有变量，第二层对齐 `--radius` |

STATUS: DONE
