# 编辑器英文界面走查与修正

分支 `codex/editor-en-1202`，基点 `1828c0e`。改前、改后各走查 36 个场景，分别在英文 1440×900、英文 390×844、中文 1440×900 下截图，每轮 108 张。英文改前 72 个场景触发至少一项检查，其中作品袋提示在每个场景重复计入。改后 72 个英文场景均通过可见文字、页宽和面板横向溢出检查。

## 提交

- `6dce88e` 修正编辑器英文文案、倾角控件裁切、窄屏撤销提示、错误提示关闭按钮和灯下控件位置。新增 `tests/test_editor_en_browser.mjs`，通过实际点击和触屏事件检查编辑器。
- 报告提交记录问题、截图位置和验收结果。

## 问题

| 位置 | 现象 | 严重程度 | 处理 | 改前 / 改后 |
| --- | --- | --- | --- | --- |
| 图层 → 光栅组 → 倾角方向，英文 1440 | 两个英文选项占 232 px，分段控件只有 144 px。「左右」被裁到只剩开头。 | 挡路 | 已修。依据已有倾角方向文案缩短两个标签，并让窄栏里的标签按可用宽度折行。 | [前](C:/dp-rel/tmp/editor-en-1202/before/en-1440x900-07-grating.png) / [后](C:/dp-rel/tmp/editor-en-1202/after/en-1440x900-07-grating.png) |
| 画布工具栏 → 撤销，英文 390 | 提示被工具栏的滚动区域裁成一条边。 | 难看 | 已修。工具栏在能放下全部按钮的手机高度允许提示伸到右侧，提示宽度受视口约束。 | [前](C:/dp-rel/tmp/editor-en-1202/before/en-390x844-03-undo.png) / [后](C:/dp-rel/tmp/editor-en-1202/after/en-390x844-03-undo.png) |
| 下载模板 → 批次缺几何，英文两种宽度 | 展开 Details 后混有中文。窄屏提示挤成半屏宽，Close 的字与底色相近，提示会挡住下面的随盘文件控件。 | 挡路 / 难看 | 已修。模板的本地校验消息按语言显示。编辑器英文提示按内容和可用宽度排版，Close 继承提示文字的颜色。实际打开了 Details 并点击 Close。 | [前](C:/dp-rel/tmp/editor-en-1202/before/en-390x844-11-template-no-batch.png) / [后](C:/dp-rel/tmp/editor-en-1202/after/en-390x844-11-template-no-batch.png) |
| 随盘文件 → 本机文件夹路径，英文两种宽度 | 输入框仍显示中文路径示例。 | 难看 | 已修。英文使用本地文件夹的英文示例。 | [前](C:/dp-rel/tmp/editor-en-1202/before/en-390x844-12-files.png) / [后](C:/dp-rel/tmp/editor-en-1202/after/en-390x844-12-files.png) |
| 标题 → 作品袋，英文两种宽度 | SVG 提示和无障碍名称混用中英文。 | 难看 | 已修。作品袋和画布名称随当前语言更新。两份 `layout.json` 记录标题检查结果。 | [前](C:/dp-rel/tmp/editor-en-1202/before/layout.json) / [后](C:/dp-rel/tmp/editor-en-1202/after/layout.json) |
| 选区工具条，英文 390 | 删除和保留按钮重复写出完整的选区说明，连续动作难扫读。 | 难看 | 已修文案。按钮在选区工具条中采用较短的 Delete contents / Keep contents，独立保留 Clear selection 和深浅填充。三个动作行仍占据盘面的上方空间。 | [前](C:/dp-rel/tmp/editor-en-1202/before/en-390x844-04-selection.png) / [后](C:/dp-rel/tmp/editor-en-1202/after/en-390x844-04-selection.png) |
| Under the lamp，英文两种宽度 | 桌面左栏盖住旋钮和高度尺。窄屏时控件压着工具栏、状态、视图切换和页脚。 | 挡路 | 已修控件可达性。桌面控件移进画布左侧，窄屏控件位于视图栏上方和工具栏右侧。验证两个控件都能点击。390 px 下控件仍叠在盘面左侧，留给网页会话决定如何同时展示完整盘面和高度尺。 | [1440 前](C:/dp-rel/tmp/editor-en-1202/before/en-1440x900-32-lamp.png) / [1440 后](C:/dp-rel/tmp/editor-en-1202/after/en-1440x900-32-lamp.png) · [390 前](C:/dp-rel/tmp/editor-en-1202/before/en-390x844-32-lamp.png) / [390 后](C:/dp-rel/tmp/editor-en-1202/after/en-390x844-32-lamp.png) |
| 窄屏图层多选 | 编组需要 Ctrl 或 Command。390 px 下用 Ctrl 点击建立了光栅组，纯触屏没有等价的多选入口。 | 挡路 | 未改。需要决定触屏多选手势或控件，涉及交互功能。 | [图层](C:/dp-rel/tmp/editor-en-1202/after/en-390x844-06-layers.png) |
| 窄屏右栏面板切换 | 先用外层 Tone 打开右栏，再用内层 Colour picture 切换，外层 Tone 仍保持展开样式。 | 小毛病 | 未改。需要决定外层按钮表示抽屉的展开状态还是内容页。内层标签正确显示当前面板。 | [彩色图](C:/dp-rel/tmp/editor-en-1202/after/en-390x844-23-colour-preview.png) |

## 截图与验收

- [改前截图目录](C:/dp-rel/tmp/editor-en-1202/before/) · [改后截图目录](C:/dp-rel/tmp/editor-en-1202/after/)。文件名按语言、视口和场景编号排列。两份 `layout.json` 有相同的 108 个场景键，逐张核对了 PNG 尺寸。
- 01–09 覆盖空页、导入及位置和尺寸、撤销、选区及深浅填充、扇形工具、图层操作、编组、组效果和倾角。10–18 覆盖模板及缺几何、随盘文件及容量错误、清单确认、另存为、坏作品和打开作品。19–30 覆盖 Tone、Colour picture 的介绍和机位、闪光灯位置错误、高度、预览不可用、拍摄说明、Advanced · Manual colour 的设定及色板、图案与参数错误、特效。31–36 覆盖三个视图、生成颜色预览和 Compare。
- 中文桌面跑了同一组场景。抽查导入、选区工具条、光栅设置、随盘文件和右栏。空页、撤销、选区、扇形、图层、光栅设置、光栅倾角和打开作品的截图与对应基线字节相同。作品袋的中文提示去掉了英文重复文字，中文画布新增中文无障碍名称。

Node 测试用 `node tests/<文件名>` 运行。浏览器显式指定本机 `chrome-headless-shell`，由 `tests/browser.mjs` 启动。前后截图时将 `EDITOR_EN_SHOTS` 指向对应目录。基线使用 `1828c0e` 中的原始编辑器文件。

| 命令中的文件 | 结果 |
| --- | --- |
| `test_editor_en_browser.mjs` | 通过，72 个英文状态、184 次控件操作、0 项失败，另完成中文对照。 |
| `test_editor.mjs` · `test_editor_rig.mjs` · `test_editor_materials.mjs` | 3 个脚本通过，覆盖迁移、选区向量、机位状态和材质。 |
| `test_design_export.mjs` | 通过，DVD、CD、BD 各自的直接和手动输入一致。 |
| `test_editor_bw_browser.mjs` | 通过，深浅填充、灯下模式及 390 px 手形工具。 |
| `test_editor_w245_browser.mjs` | 18 项通过，0 项浏览器错误。 |
| `test_editor_desk_browser.mjs` | 35 项通过，8 张截图，0 项错误。 |
| `test_editor_texlib_browser.mjs` | 通过，色板、材质上限、600×600 灯下预览、对照和重新打开作品，0 项错误。 |
| `test_editor_fit_browser.mjs` | 通过，206 个测量结果。 |
| `test_template_download.mjs` · `test_disc_files.mjs` | 通过，模板 3 项、随盘文件 7 条断言。 |

Python 命令为 `python -X utf8 -B -m pytest -n 2 -p no:cacheprovider "--basetemp=C:/dp-rel/tmp/editor-en-1202/pytest" "--ignore-glob=*b[l]ind*" tests/test_troubleshoot.py`，5 项通过。排障数据中没有指向本次编辑文件的引用，无需重新定位。

## 未测和待决定

- 两个英文尺寸使用本机夹具，路径检查和模板下载由小响应驱动。原生文件对话框由测试替代，另存和打开使用编辑器的序列化结果。真实模板 ZIP 内容、真实随盘目录、实体盘、实体手机拍摄和刻录均未测。彩色预览的走查截图使用夹具画面，既有材质库测试另走本地 Python 核心。
- 测试使用 DVD 编辑工作流。CD、BD 的导出规则有回归，未做对应盘种的两尺寸截图走查。用户图层名用一个中文样例验证保留原文。
- 390 px 灯下盘面、纯触屏多选和右栏两个层级的按钮状态见问题表。此次限定编辑器文案及 CSS。
- 结束前 C 盘 8.39 GB、D 盘 3.74 GB 可用。临时输出在 C 盘指定目录。本卡所有提交均在 `codex/editor-en-1202`，没有推送或合并。

STATUS: DONE
