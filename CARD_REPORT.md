# 生成刻录文件的进度

## 提交

- `eb88d72` 在预览页显示合成计时和中英文镜像阶段，并加入浏览器回归测试。
- 本报告提交记录了接口调查、测试结果和截图。

基点为 `153edc8`，交付分支为 `codex/gen-progress-1202`。

## 进度的来路

- **合成。** `POST /api/compose` 在 HTTP 请求中直接调用 `Backend.compose_document`，等 `compose_file` 写好标签、统计实际纹理后才返回 JSON。它没有任务 ID，`/api/run` 的操作列表也没有 `compose`。核心的 `compose_file` 已会发准备 1%、5%、逐批行进度和完成事件，例如在 CLI 设置 `DISCPROBE_EVENTS` 时可收到 JSONL。网页这条请求没有独立的事件出口，`/api/events` 无法跟踪它。
- **镜像。** `POST /api/run` 启动 `image` 子进程并返回任务 ID。子进程的 `ui.stage` 产生 `type: "progress"`、`stage` 和 `fraction`（0 到 1）。网页从 `/api/events` 接收 SSE，按 `job` 选出自己的事件。写入前依次是 1%、3%、5%、7%、10%，扇区写入使用 10% 到 96%，之后是自检 97%、保存预览 99% 和就绪 100%。

## 改法

合成请求开始时，预览用原有的不定进度条显示“正在合成材质”和每秒更新的已用时间。进入镜像阶段后，同一个进度条开始显示核心的百分比。合成缺少可量化的数据，这样就无需给两段工作分配假定权重。镜像阶段仍取已收到的最大百分比，迟到的小值不会拉回进度条。

中文使用核心已知阶段的对应文案，英文沿用核心阶段名。事件缺少 `stage` 时显示原来的通用文案和百分比。带阶段名的事件在写镜像时显示剩余时间估算，准备和自检等里程碑只显示阶段和百分比。

## 前后截图

基线来自 `153edc8` 的两个网页模块，前后共用同一个 Chrome Headless Shell 夹具。合成回复被挂起到能看到计时，镜像事件按核心格式逐条送入。12 张原图保存在 `C:/dp-rel/tmp/gen-progress-1202/screenshots/`。

| 语言和版本 | 合成请求等待时 | 镜像 5% | 镜像自检 97% |
| --- | --- | --- | --- |
| 中文，改前 | [合成](../../tmp/gen-progress-1202/screenshots/before-zh-compose.png) | [5%](../../tmp/gen-progress-1202/screenshots/before-zh-image-5.png) | [97%](../../tmp/gen-progress-1202/screenshots/before-zh-image-97.png) |
| 中文，改后 | [合成](../../tmp/gen-progress-1202/screenshots/after-zh-compose.png) | [5%](../../tmp/gen-progress-1202/screenshots/after-zh-image-5.png) | [97%](../../tmp/gen-progress-1202/screenshots/after-zh-image-97.png) |
| 英文，改前 | [合成](../../tmp/gen-progress-1202/screenshots/before-en-compose.png) | [5%](../../tmp/gen-progress-1202/screenshots/before-en-image-5.png) | [97%](../../tmp/gen-progress-1202/screenshots/before-en-image-97.png) |
| 英文，改后 | [合成](../../tmp/gen-progress-1202/screenshots/after-en-compose.png) | [5%](../../tmp/gen-progress-1202/screenshots/after-en-image-5.png) | [97%](../../tmp/gen-progress-1202/screenshots/after-en-image-97.png) |

## 验收结果

浏览器统一走 `tests/browser.mjs` 和 Chrome Headless Shell。测试临时文件、Disc Lab、ISO 和截图都写入 C 盘的本卡临时目录。Git 共用元数据位于 D 盘，分支提交使用该元数据。

| 命令 | 结果 |
| --- | --- |
| `node --test tests/test_generation_progress_browser.mjs` | 基线和改后各 1 通过。改后测试以中英文分别覆盖 9 个命名阶段和无名称的旧事件，验证计时更新、阶段标签、百分比、迟到小值和其他任务的事件。截图运行设置 `GENERATION_PROGRESS_SHOTS`，基线额外设置 `GENERATION_PROGRESS_BASELINE=1`。 |
| `node --test tests/test_grating_group_browser.mjs` | 1 通过。开跑前 C 盘超过 10 GiB，场景结束后测试清理虚拟盘与镜像。 |
| `node --test tests/test_design_export.mjs tests/test_editor.mjs tests/test_web_errors_browser.mjs` | 3 通过。覆盖 DVD、CD、BD 导出输入，编辑器兼容性与三种双语错误路径。 |
| `node --test tests/test_novice_flow_browser.mjs` | 1 通过，16 项检查通过。 |
| `node --test tests/test_flow_navigation_browser.mjs` | 1 通过，覆盖预览返回、刷新、深链接与失败恢复。 |
| `python -X utf8 -B -m pytest -n 2 -p no:cacheprovider "--ignore-glob=*b[l]ind*" --basetemp C:/dp-rel/tmp/gen-progress-1202/pytest tests/test_troubleshoot.py` | 5 通过。排障引用没有指向本次移动的行，无需迁移。 |

## 核心配合和未测

合成若要显示真实批次或行数，需要核心把合成事件通过带任务 ID 的接口或单独的响应流交给网页，并提供已处理行数和总行数。本次在现有接口下交付计时。刷新浏览器后如果通过既有的 `/api/image-job` 快照恢复任务，快照只有百分比，恢复界面仍显示通用阶段。

耗时数分钟的真实彩色合成等待、实体光驱和实盘刻录未测。当前交付无需额外决定。若要安排后续核心工作，需要决定合成事件采用任务接口还是流式响应。

STATUS: DONE
