# 编辑器视觉层级 · 交卡报告

分支 `codex/editor-hier-1202`，基点 `eca28c7`。

## 提交与改动

- `bf63b62`（W26）。刻录网格、画布视图、彩色图与影调标签、拍摄高度、光栅组效果与方向、手动配色等分段开关的选中态使用纸面次底加墨色细线。工具、图层图标、材质、手机型号单选和移动端面板按钮也各有清晰的选中与悬停反馈。原有 ARIA 状态继续由控件更新。
- `bf63b62`（W27）。手机设置、拍摄高度、生成彩色预览排在教程前面，两处拍照说明都默认折叠，展开状态存在编辑器页面内。「生成彩色预览」和手动填充都使用现有的次要按钮外框，预览暂不可用时在按钮下方给出原因。右下角启用的「下一步」保留实心主按钮层级。
- `bf63b62`（W18）。文件内容读完后按作品类型初始化面板，补上保存的黑白作品直接打开时的时序缺口。彩色面板顶部沿用「只刻黑白图不用这一步」提示。浏览器测试检查了黑白作品重开、教程默认折叠、展开状态跨面板重绘及收起。
- 本报告为单独提交。开发与交卡只在本地工作分支进行。

## 首屏坐标

1440×900，右栏滚动量为 0。表中是控件上沿相对视口的 CSS 像素。纸色与夜色的坐标相同。星号表示该控件未完整落在当前右栏首屏内。

| 作品与语言 | 手机标题 | 闪光灯位置输入 | 确认闪光灯位置 | 按手机型号选择 | 拍摄高度 | 生成彩色预览 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 彩色 · 中 | 634 → 188 | 734 → 288 | 774* → 328 | 820* → 374 | 980* → 516 | 1087* → 605 |
| 彩色 · 英 | 738 → 188 | 875* → 325 | 915* → 365 | 961* → 411 | 1139* → 571 | 1246* → 660 |
| 空作品 · 中 | 709 → 274 | 810* → 375 | 850* → 415 | 896* → 461 | 1013* → 560 | 1144* → 649 |
| 空作品 · 英 | 813* → 274 | 950* → 411 | 990* → 451 | 1036* → 497 | 1171* → 615 | 1321* → 704 |

- 确认位置、型号入口、高度与生成按钮在以上八种桌面组合中都完整可见。空作品的预览按钮按原有条件禁用。英文空作品的按钮提示在 1440×900 右栏底部可部分看到，滚动可读完整。
- 390×844 打开相应面板后，彩色作品生成按钮的上沿从中文 1170、英文 1234 移到 677、696，均完整可见。空作品从 1206、1291 移到 699、739，分别在面板底缘部分可见和刚到面板底缘，滚动后可读按钮及提示。
- 32 组对照的「下一步」上沿坐标一致，桌面 y=802，手机 y=772。黑白作品在桌面保存作品入口从「彩色图」切到「影调」，手机对照用「影调」面板。光栅组对照用「图层」面板和组内选中项。

## 并排截图

左为 `eca28c7`，右为改后。用相同的本地样图、保存作品和浏览器参数。手机截图先点开对应侧栏，彩色截图选中图片以显示可用的生成按钮。共 32 张对照、64 张原图。[改前坐标和样式](<C:/dp-rel/tmp/editor-hier-1202/screens/before/measurements.json>) · [改后坐标和样式](<C:/dp-rel/tmp/editor-hier-1202/screens/after/measurements.json>)

| 作品 | 视口 | 纸色 · 中 | 纸色 · 英 | 夜色 · 中 | 夜色 · 英 |
| --- | --- | --- | --- | --- | --- |
| 彩色作品 | 1440×900 | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/colour-light-zh-1440x900.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/colour-light-en-1440x900.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/colour-dark-zh-1440x900.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/colour-dark-en-1440x900.png>) |
| 彩色作品 | 390×844 | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/colour-light-zh-390x844.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/colour-light-en-390x844.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/colour-dark-zh-390x844.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/colour-dark-en-390x844.png>) |
| 黑白作品 | 1440×900 | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/bw-light-zh-1440x900.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/bw-light-en-1440x900.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/bw-dark-zh-1440x900.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/bw-dark-en-1440x900.png>) |
| 黑白作品 | 390×844 | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/bw-light-zh-390x844.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/bw-light-en-390x844.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/bw-dark-zh-390x844.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/bw-dark-en-390x844.png>) |
| 新建空作品 | 1440×900 | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/empty-light-zh-1440x900.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/empty-light-en-1440x900.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/empty-dark-zh-1440x900.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/empty-dark-en-1440x900.png>) |
| 新建空作品 | 390×844 | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/empty-light-zh-390x844.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/empty-light-en-390x844.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/empty-dark-zh-390x844.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/empty-dark-en-390x844.png>) |
| 光栅组 | 1440×900 | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/grating-light-zh-1440x900.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/grating-light-en-1440x900.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/grating-dark-zh-1440x900.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/grating-dark-en-1440x900.png>) |
| 光栅组 | 390×844 | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/grating-light-zh-390x844.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/grating-light-en-390x844.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/grating-dark-zh-390x844.png>) | [对照](<C:/dp-rel/tmp/editor-hier-1202/screens/paired/grating-dark-en-390x844.png>) |

## 搜索与验收

`rg` 搜索了分段组、图标按钮、右栏标签和选项类名，画布视图、光栅和手机控件的数据属性，教程和预览的中英文原文，以及移除的 `rememberColourIntro`、`COLOUR_INTRO_SEEN`、`colourIntroSeen`、`dp-colour-intro-seen`。对 `tests/` 搜索命中下表对应测试，并在 `discprobe/web/` 搜索确认移除项已无调用。编辑器的用户可见文字沿用原文。[完整 rg 命令和命中记录](<C:/dp-rel/tmp/editor-hier-1202/logs/rg.txt>)

浏览器测试逐个用 `D:/studio/kit/browsers/` 下的 chrome-headless-shell 154.0.8037.57，统一由 `tests/browser.mjs` 启动。运行日志均通过浏览器回退检查。

| 命令或入口 | 结果 |
| --- | --- |
| `node tests/test_editor_rig.mjs` | 通过，手机与高度门槛、5 个标准和 255 个自定义机位的色表、W18 默认标签与提示 |
| `node tests/test_editor.mjs` | 通过，工程迁移、已知选区与共享测试向量 |
| `node tests/test_editor_en_browser.mjs` | 通过，72 个状态、127 次操作、0 个布局或交互发现 |
| `node tests/test_editor_bw_browser.mjs` | 通过，两种直接填充、拟真预览切换、390 px 手形工具触控 |
| `node tests/test_editor_desk_browser.mjs` | 通过，35 项检查、8 张截图、0 个错误 |
| `node tests/test_editor_w245_browser.mjs` | 通过，18 项验收、0 个错误 |
| `node tests/test_editor_texlib_browser.mjs` | 通过，58 个预览候选、预览对照与重开、方向箭头、撤销、ICC，0 个浏览器错误 |
| `node tests/test_touch_group_browser.mjs` | 通过，中英手机触控与桌面指针共 3 个场景，包含分组、角度及无障碍状态 |
| `node tests/test_web_limits_browser.mjs` | 1 通过，编辑器范围限制、提示及修复 |
| `test_grating_group_browser.mjs` 的编辑器部分 | 用不接光驱的本地页面夹具执行原断言，分组、默认角度、可见性、重复角度校验、撤销和重做均通过 |
| `node capture.mjs states` | 纸色和夜色均通过默认、选中、悬停、键盘焦点、禁用验证 |
| `python -X utf8 -B -m pytest -n 2 -p no:cacheprovider --basetemp=C:/dp-rel/tmp/editor-hier-1202/pytest "--ignore-glob=*b[l]ind*" tests/test_editor_pose_swatches.py::test_web_rig_panel_node` | 1 通过，4.38 秒 |
| `python -X utf8 -B -m discprobe selftest` | 通过，1518 项 `ok`、0 项 `FAIL`，退出码 0，耗时 768.16 秒。Windows 按例跳过 Linux SG_IO，日志含模拟失败用例输出 |
| `git diff --check`、Impeccable `detect --json` | 通过，机械检查 0 项发现 |

[主测试结果](<C:/dp-rel/tmp/editor-hier-1202/logs/results.json>) · [补充测试结果](<C:/dp-rel/tmp/editor-hier-1202/logs/supplemental.json>) · [键盘及控件状态](<C:/dp-rel/tmp/editor-hier-1202/screens/states/measurements.json>) · [selftest 日志](<C:/dp-rel/tmp/editor-hier-1202/logs/selftest.txt>)

## 未测与待决定

- `test_grating_group_browser.mjs` 的导出、生成中刷新和刻录页往返未测。该段会生成约 4 GB 的整盘镜像，按卡保留为未测。光栅组界面已由上表的浏览器测试和中英截图覆盖。
- 真实光驱、实盘刻录以及光学效果未测。截图和预览交互用本地测试夹具。
- 当前无需人工决定。跑大测试前和交卡时均核对 C、D 盘，交卡检查分别剩余 16.19 GB、106.19 GB。

STATUS: DONE
