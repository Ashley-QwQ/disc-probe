# 窄屏和英文界面走查与修正

分支 `codex/web-narrow-en-1201`，基点 `616d2e8`。复用第一轮的 3 张截图与对应指标，补齐后核对了 13 个场景。前后各有 52 张浅色截图和 13 张英文窄屏夜色截图。390 px 下，布局视口和页面滚动宽度都等于 390 px 的组合由 12/39 增至 39/39。

## 提交

- `247261e` 修复场景画布撑宽视口的问题，使窄屏页头和页脚操作留在屏内。调整大厅的状态区、新作品的版本号、书架返回按钮、导出说明与视图切换，以及刻录页的键盘提示。
- `e95258f` 往期作品按所选语言设置标题与无障碍名称，英文单件数量显示为 `1 work`。中文印刷标题保留英文副题。
- `876f132` 加入 390×844 英文触屏回归，检查大厅、导出和刻录的视口宽度、可见文字及主操作。
- `70a1509` 在窄屏收起新作品的页头字标时保留原 SVG 的定义，使表单抬头的 D 完整显示。

## 问题表

截图链接指向改前现场。两种语言都受影响时，选一张代表截图，其他组合可按下表的文件名查找。

| 页面 | 语言 | 宽度 | 现象 | 证据 | 严重程度 | 状态及归属 |
| --- | --- | --- | --- | --- | --- | --- |
| 大厅 | 中、英 | 390 px | 布局视口被撑到 437 px，右侧工具和右下主按钮被裁。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/lobby-en-390x844-light.png) | 挡路 | 已修，网页布局 |
| 大厅 | 英 | 390 px | 状态区偏窄，找盘和引导文案多次折行并压到灯具轮廓。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/lobby-en-390x844-light.png) | 难看 | 已修，网页布局 |
| 新作品 | 中、英 | 390 px | 布局视口为 437 px，下一步和表单右侧被裁。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/newwork-en-390x844-light.png) | 挡路 | 已修，网页布局 |
| 新作品 | 中、英 | 390 px | 版本号和选盘环叠在一起。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/newwork-en-390x844-light.png) | 难看 | 已修，网页布局 |
| 新作品 | 中、英 | 390 px | 表单字标的 D 缺了彩色半盘，外观看成竖笔。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/newwork-en-390x844-light.png) | 难看 | 已修，网页布局 |
| 新作品 | 中 | 390、1440 px | 表单标签写成「盘类型 / Disc type」。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/newwork-zh-1440x900-light.png) | 小毛病 | 未修，产品确认是否保留双语标签 |
| 往期作品 | 中、英 | 390 px | 布局视口为 437 px，列表和右侧设置被裁。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/pastworks-en-390x844-light.png) | 挡路 | 已修，网页布局 |
| 往期作品 | 英 | 390、1440 px | 大标题仍是「往期作品」，英文只出现在副题。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/pastworks-en-1440x900-light.png) | 难看 | 已修，网页文案 |
| 往期作品 | 英 | 390、1440 px | 单件计数显示 `1 works`。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/pastworks-en-390x844-light.png) | 小毛病 | 已修，随同标题文案提交 |
| 书架 | 中 | 390 px | 返回按钮被同一行的工具挤窄，「上一步」折成两行。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/shelf-zh-390x844-light.png) | 难看 | 已修，网页布局 |
| 导出 | 中、英 | 390 px | 布局视口为 437 px，主按钮和检查项右侧被裁。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/export-en-390x844-light.png) | 挡路 | 已修，网页布局 |
| 导出 | 中、英 | 390、1440 px | 预览说明挤进窄框并压住视图切换。 | [390](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/export-en-390x844-light.png) · [1440](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/export-en-1440x900-light.png) | 难看 | 已修，网页布局 |
| 刻录空闲 | 中、英 | 390 px | 布局视口为 489 px，滑动确认和表单右侧被裁。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/burn-idle-en-390x844-light.png) | 挡路 | 已修，网页布局 |
| 刻录中 | 中、英 | 390 px | 布局视口为 489 px，刻录状态按钮超出可见区域。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/burn-running-en-390x844-light.png) | 挡路 | 已修，网页布局 |
| 刻完 | 中、英 | 390 px | 布局视口为 489 px，读回结果右侧和下一步按钮被裁。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/burn-done-en-390x844-light.png) | 挡路 | 已修，网页布局 |
| 刻录中与刻完 | 中、英 | 390 px | 收回视口宽度后复查发现，键盘模式的 `Enter` 在按钮内竖排。 | [中间截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/detail/burn-keyboard-intermediate.jpg) | 难看 | 已修，网页布局 |
| 传真机新闻 | 中、英 | 390 px | 布局视口为 437 px，报纸栏和右上工具被裁。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/fax-en-390x844-light.png) | 挡路 | 已修，网页布局 |
| 传真机新闻 | 英 | 390、1440 px | 社区盘名混有「海存 POSO」「标准 74min CD」等来源原文，结果标签已是英文。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/fax-en-1440x900-light.png) · [可见文字](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/metrics.json) | 小毛病 | 未修，社区数据维护者确认通用盘名是否补英文显示名 |
| 帮助／排障 | 中、英 | 390 px | 布局视口为 437 px，引导的关闭按钮和正文右边被裁。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/help-en-390x844-light.png) | 挡路 | 已修，网页布局 |
| 编辑器 | 中、英 | 390 px | 有选中图层时，左侧工具列底端的手形工具只显示一部分。 | [截图](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/editor-en-390x844-light.png) | 难看 | 编辑器，未修 |

拍照／校准的首次等候页和学习页未见整页横向滚动。学习页的长命令仍可在代码块内横向滚动。「中文」语言入口保留原文，也是新增测试的唯一 CJK 白名单项。

## 前后截图

截图目录为 [shots](C:/dp-rel/tmp/web-narrow-en-1201/shots)，原始指标见 [改前 metrics.json](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/metrics.json) 和 [改后 metrics.json](C:/dp-rel/tmp/web-narrow-en-1201/shots/after/metrics.json)。每行的场景名在 `before/` 和 `after/` 中各有以下五个后缀，文件名格式为 `场景名-后缀.png`。

- `zh-1440x900-light`
- `en-1440x900-light`
- `zh-390x844-light`
- `en-390x844-light`
- `en-390x844-dark`

| 页面 | 场景名 | 390×844 英文浅色改前 | 390×844 英文浅色改后 |
| --- | --- | --- | --- |
| 大厅 | `lobby` | [改前](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/lobby-en-390x844-light.png) | [改后](C:/dp-rel/tmp/web-narrow-en-1201/shots/after/lobby-en-390x844-light.png) |
| 新作品 | `newwork` | [改前](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/newwork-en-390x844-light.png) | [改后](C:/dp-rel/tmp/web-narrow-en-1201/shots/after/newwork-en-390x844-light.png) |
| 往期作品 | `pastworks` | [改前](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/pastworks-en-390x844-light.png) | [改后](C:/dp-rel/tmp/web-narrow-en-1201/shots/after/pastworks-en-390x844-light.png) |
| 书架 | `shelf` | [改前](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/shelf-en-390x844-light.png) | [改后](C:/dp-rel/tmp/web-narrow-en-1201/shots/after/shelf-en-390x844-light.png) |
| 导出 | `export` | [改前](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/export-en-390x844-light.png) | [改后](C:/dp-rel/tmp/web-narrow-en-1201/shots/after/export-en-390x844-light.png) |
| 刻录空闲 | `burn-idle` | [改前](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/burn-idle-en-390x844-light.png) | [改后](C:/dp-rel/tmp/web-narrow-en-1201/shots/after/burn-idle-en-390x844-light.png) |
| 刻录中 | `burn-running` | [改前](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/burn-running-en-390x844-light.png) | [改后](C:/dp-rel/tmp/web-narrow-en-1201/shots/after/burn-running-en-390x844-light.png) |
| 刻完 | `burn-done` | [改前](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/burn-done-en-390x844-light.png) | [改后](C:/dp-rel/tmp/web-narrow-en-1201/shots/after/burn-done-en-390x844-light.png) |
| 拍照／校准 | `photo` | [改前](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/photo-en-390x844-light.png) | [改后](C:/dp-rel/tmp/web-narrow-en-1201/shots/after/photo-en-390x844-light.png) |
| 学习 | `learn` | [改前](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/learn-en-390x844-light.png) | [改后](C:/dp-rel/tmp/web-narrow-en-1201/shots/after/learn-en-390x844-light.png) |
| 传真机新闻 | `fax` | [改前](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/fax-en-390x844-light.png) | [改后](C:/dp-rel/tmp/web-narrow-en-1201/shots/after/fax-en-390x844-light.png) |
| 帮助／排障 | `help` | [改前](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/help-en-390x844-light.png) | [改后](C:/dp-rel/tmp/web-narrow-en-1201/shots/after/help-en-390x844-light.png) |
| 编辑器 | `editor` | [记录](C:/dp-rel/tmp/web-narrow-en-1201/shots/before/editor-en-390x844-light.png) | [记录](C:/dp-rel/tmp/web-narrow-en-1201/shots/after/editor-en-390x844-light.png) |

截图使用 `node C:/dp-rel/tmp/web-narrow-en-1201/audit.mjs before` 和 `node C:/dp-rel/tmp/web-narrow-en-1201/audit.mjs after`，局部修正后补拍对应的窄屏图。用 `python -X utf8 -B C:/dp-rel/tmp/web-narrow-en-1201/check_shots.py` 逐张核对了 130 张 PNG 的尺寸。两组均记录到 0 张有未捕获 JS 错误的截图。

## 测试

浏览器仅用 `chrome-headless-shell`，`TEMP`、`TMP` 和 pytest 临时目录均设在本卡目录下。相关脚本 9/9 通过。

| 命令 | 结果 |
| --- | --- |
| `node tests/test_narrow_en_browser.mjs` | 3 页通过。大厅点按进新作品，导出点按触发模拟生成回调，刻录点按确认框后拖动滑块触发模拟刻录回调。 |
| `node tests/test_pastworks_browser.mjs` | 2 种宽度、8 组作品纸版面通过，大厅文件盒入口和触摸滚动通过。 |
| `node tests/test_shelf_nav_browser.mjs` | 10 条书架记录的导航与标定交接通过。 |
| `node tests/test_brand_browser.mjs` | 3 个字标及字体场景通过。 |
| `node tests/test_faxnews_browser.mjs` | 3 个传真报纸场景通过。 |
| `node tests/test_photo_wire_browser.mjs` | 1 项浏览器集成用例通过，包括模拟手机页、照片状态与回退。 |
| `node tests/test_web_retry_browser.mjs` | 12 个读取重试场景、2 个继续测量场景及只读恢复检查通过。 |
| `node tests/test_flow_navigation_browser.mjs` | 1 个流程套件通过，覆盖历史导航、刷新、书架直达链接、CSP 及两种主题。 |
| `node tests/test_newplan_disc_browser.mjs`，设 `NEWPLAN_STARTER_ONLY=1` | 4 个空白盘与起始标定组合通过。 |

```powershell
python -X utf8 -B -m pytest -n 2 --basetemp=C:/dp-rel/tmp/web-narrow-en-1201/pytest -o cache_dir=C:/dp-rel/tmp/web-narrow-en-1201/pytest-cache "--ignore-glob=*b[l]ind*" tests/test_web_guidance.py tests/test_troubleshoot.py
```

Python 测试 8 通过，0 失败，包含排障的双语数据、引用行号、检索和 CLI／HTTP 一致性。修改的文件没有排障来源引用需要重定位。

## 范围与待定

- 走查用 `newplan_lab_fixture.py` 的空白虚拟盘和批次数据，补了一个历史作品与一个待拍照的 CD 批次。刻录中的进度和刻完后的抽样回读用页面回调注入。现有 `afterburn`、`grating_group` 等会生成 ISO 的完整浏览器流程未跑。新作品浏览器用例选了空白盘分支，跳过会生成 ISO 的已写盘场景。未接物理光驱、弹托盘、刻盘、生成 ISO 或联网上传。
- 截图服务拦截作业入口，因而大厅和新作品有些截图显示检测中或检测失败。导出走的是待选批次的预览，真实 ISO 生成和灯下模型成像未测。拍照截图使用本机等候页，真实手机 LAN 连接、拍照和上传未测。
- 编辑器按卡只记录。网页修正集中在布局和文案。中文印刷页的英文副题、社区提交的原盘名和品牌名保留。通用盘名是否增加英文显示名、中文新作品表单是否保留英文对照，分别由社区数据维护者和产品确认。
- 续跑时 C、D 盘均达到恢复阈值。每轮仅起一个 Lab，结束后清理其目录。所有提交均在本卡分支完成，未推送、未合并。

STATUS: DONE
