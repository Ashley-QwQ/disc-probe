# 触屏图层多选与编组

工作分支 `codex/touch-group-1202`，基点 `4ca5347`。本地提交，未推送、未合并。

## 提交

- `820bcda` 在图层标题行加上「多选 / Select」。主指针为低精度指针（如触屏）或窗口宽度 ≤ 850 px 时显示，沿用编辑器的 `.ib` 按钮样式。按钮文字提供可访问名称，`aria-pressed` 随多选状态更新。
- 该提交复用 `S.picked` 和 `pickRows`。开启后从空集合开始，轻点图层行切换该行的选择，不改变当前图层，也不会打开浮动条。选中至少两个未编组图层后出现「编组」。编组成功、手动关闭或切换回宽屏鼠标模式时清空多选。宽屏鼠标仍使用 Ctrl、Command 或 Shift。组的排列、光栅效果和撤销快照沿用原逻辑。

## 浏览器验收

使用 `chrome-headless-shell` 154.0.8037.57 和 `tests/browser.mjs`。临时脚本 `node C:/dp-rel/tmp/touch-group-1202/touch-group-browser.mjs` 通过以下 3 组场景。触屏场景使用移动 UA、`Emulation.setTouchEmulationEnabled` 和 CDP 触点事件。

| 场景 | 验收结果 | 截图 |
| --- | --- | --- |
| 中文 390 × 844 | 导入两图，开启多选，点选、取消和重新点选。两行选中后编组，确认开关自动关闭，两层的光栅倾角输入为 0° 和 6°。 | [多选](C:/dp-rel/tmp/touch-group-1202/screenshots/zh-390x844-picking.png) · [光栅组](C:/dp-rel/tmp/touch-group-1202/screenshots/zh-390x844-grating.png) |
| 英文 390 × 844 | 同样通过完整流程。两种语言都核对了可访问名称和按下状态，并验证手动关闭时清空选择、点选时保持当前图层和浮动条状态。 | [Select](C:/dp-rel/tmp/touch-group-1202/screenshots/en-390x844-picking.png) · [Grating group](C:/dp-rel/tmp/touch-group-1202/screenshots/en-390x844-grating.png) |
| 中文 1440 × 900 | 鼠标模式隐藏开关，Ctrl 和 Shift 点选均可编组。也验证了同宽度的低精度指针会显示开关，以及鼠标模式 850 px 显示、851 px 隐藏。 | [桌面光栅组](C:/dp-rel/tmp/touch-group-1202/screenshots/zh-1440x900-grating.png) |

## 回归测试

| 命令 | 结果 |
| --- | --- |
| `node tests/test_grating_group_browser.mjs` | 通过。覆盖桌面多选、编组、倾角、撤销、生成光栅文件和返回编辑器。开跑时 C 盘 16.69 GiB，D 盘 3.74 GiB。Disc Lab 目录及镜像已清理。 |
| `node tests/test_editor_en_browser.mjs` | 通过。72 个英文状态，125 次控件操作，0 项发现。 |
| `node tests/test_editor_bw_browser.mjs` | 通过。两种直接填色、灯下模式切换及 390 px 触屏平移。 |
| `node tests/test_editor_w245_browser.mjs` | 通过。18 项检查，0 个浏览器错误。 |
| `node tests/test_editor_desk_browser.mjs` | 通过。35 项检查，8 张截图，0 个浏览器错误。 |
| `node --test tests/test_editor.mjs tests/test_editor_rig.mjs` | 2 个测试文件通过，0 个失败。 |
| `python -X utf8 -B -m pytest -p no:cacheprovider -n 2 "--ignore-glob=*b[l]ind*" --basetemp C:/dp-rel/tmp/touch-group-1202/pytest tests/test_troubleshoot.py` | 5 项通过。引用校验通过，无需调整引用行号。 |
| `node --check discprobe/web/home/design.js`、`git diff --check` | 均通过。 |

`TEMP` 和 `TMP` 均设为 `C:/dp-rel/tmp/touch-group-1202/`，临时文件和日志也在该目录。未连接实际光驱或刻盘。真机及实际读屏软件未测，可访问名称和状态已通过 Chromium 可访问性树核对。卡片范围内没有待决定的问题。

STATUS: DONE
