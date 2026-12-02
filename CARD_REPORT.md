# 社区提示卡交付报告

工作树：`D:/dp-dev/community`，分支：`dev/community-presets`。仅在本分支提交，没有推送、合并或切换分支。

## 按提交交付

- `39c41a0`：更新 DIS 研究数据，收录社区文字参数与内置预设，归并复用报告，保留不完整证据。
- `138b32d`：定义 `dp-community` v1，增加严格校验器、可重复生成工具、线上及包内数据，补充 `news/README.md` 维护步骤。
- `93fb5ef`：核心下载/缓存/回退、CLI 筛选和主动导入，补齐中文帮助与 guide 提示。
- `e65a1b5`：保留重复出处的原始数值字典，核对同日帖子时间，修正最早出处，追加 I171 的新复用报告。
- `a211d86`：CLI JSON 只输出筛选结果，导入被拒时明确报错，增加 Windows 源码打包阶段和 wheel 回退文件校验。
- 本网页提交：本地社区 API、传真机浏览和次要导入按钮、新作品提示、相关浏览器测试，以及本报告。

## 数据及出处

本轮主刷新窗口为 `2026-11-13T00:46:21Z` 到 `2026-11-17T01:38:57Z`（多伦多仍是 11 月 16 日）。只通过 `gh` 只读访问 DIS GitHub：62 个更新过的 issue/PR、35 个 discussion、14 个 release、26 个 commit；另检查 PR review/comment，得到 2 条 review 文字。discussion 的 comments/replies 做了分页，包括超过 100 条评论的帖子。最后对同日重复帖补查创建时间，未将补查误记为整库重新刷新。

原始抓取与检查脚本在 `F:/dp-dev-tmp/community/`：`issues.json`、`discussions.json`、`releases.json`、`commits.json`、`pr-reviews.json`、`fetch.json`、`earliest-audit.json`。没有下载附件图片、ZIP 或外部购买链接内容。图片中的数值未猜测。

相对卡开始时的文件，新增 **27 个 canonical id**（社区 17、内置独立数值组 10），修改 **30 个既有 entry**。原有 24 条空参数复用报告归到原数值记录，12 条不完整/指代不清记录移入 `skipped`，另有 6 个既有重复数值 id 归并。原始报告及重复来源的数值字典均保留。因此 `entries` 从 178 变为 **163**，不是简单追加后的条数；`skipped` 从 17 变为 **34**。具体对应关系在最后一条 `updates` 的 `merged`、`consolidated_reuse`、`moved_to_skipped`。

新增 id：

```text
D328-1 D337-1 D340-1 D344-1 D352-1 D360-1 D362-1 D363-1 D365-1
I308-1 I329-1 I332-1 I335-1 I339-1 I341-1 PR298-3 PR368-1
DIS160-bd-r-ritek-10x DIS160-bd-r-sl-25gb DIS160-bd-r-verbatim-64099
DIS160-cd-74 DIS160-cd-80 DIS160-dvd-5-120mm DIS160-dvd-5-80mm
DIS160-ritek-medical-aqua DIS160-verbatim-dvd-plus-r-azo-43498
DISmain-verbatim-dvd-plus-rw-94520-95043
```

修改 id（含仅补充来源/复用报告的记录）：

```text
D107-22 D109-1 D127-1 D169-1 D191-1 D208-1 D210-1 D214-1 D216-1 D275-1
I119-1 I132-1 I144-1 I171-1 I228-1 I248-1 I25-1 I311-1 I327-1 I35-1
I36-1 I41-1 I50-1 I53-1 I58-1 I60-1 I65-1 I74-1 I79-1 I87-1
```

新的结果说明包括：I327 在另一台光驱上“almost worked”，标为 `partly`，不把评论者的 MID 当作原作者确认的 MID；D275 商务版复用报告仍保留原来的部分有效结论；I171 增加另一位用户的首次尝试报告。D352 同组数值在新批次有效、旧批次失败，两个结果都写明。I329/D349 保留圈码和多批次不可通用的提醒。

内置来源完整记录 **v1.6.0 的 17 条**和 **main 的 6 处变更**，后者为 1 条新预设、5 条 MID/圈码描述更新。使用只读本地克隆；`gh` 核实远端 main 同为 `28310c8700646808bffa434feb2db68ab2c26a50`，v1.6.0 为卡指定的 `4915b7d`。同值预设不另造独立数值组，但在 `source` / `additional_sources` 中保留标签/提交、内置 id、描述、贡献者用户名及 GPL-3.0-or-later。标准预设、DIS 声称实测/验证、社区实际结果分开陈述，未标成 DP 实测。

同日重复帖额外核对：I132 早于 I94、D133；I311 早于 D313；I335 早于 D336。保留最早出处，时间证据写入 `updates.earliest_source_timestamps`。

## 下发与程序行为

`news/community.json` 与 `discprobe/web/home/faxnews/community.json` 一致，**169,234 字节**，163 条，数据日期 `2026-11-17`。SHA-256：

```text
f89392ba00699001e983bc9d4c5dcb7dddc14026b6f8f81b1ff341b6b6c291ff
```

生成：`python -X utf8 tools/build_community_feed.py`；检查：同命令加 `--check`。维护顺序已写入 `news/README.md`：改研究数据 → 生成两份 → 提交 → 用户决定进 main → 用户下次取传真时更新。`.gitattributes` 保持两份生成文件的字节，避免 Windows 换行转换破坏重复生成检查。

`community.get_community()` 复用传真机的 DNS 检查、固定解析地址、HTTPS/重定向检查、公网限制、超时和 1 MiB 上限。顺序为 GitHub Raw → jsDelivr → 独立社区缓存 → 包内。坏 JSON、坏字段、长度、重复 id、日期、链接、非有限数等都当作来源失败。返回 `from`、数据日期、总条数、实际来源和错误记录。网页选盘时只读缓存/包内；传真机取报纸时才刷新社区数据。

CLI：`python -m discprobe community`，支持卡要求的全部筛选参数和 JSON。类型是硬筛选；MID、扇区数、品牌/型号文字作为候选匹配，按 MID 完全一致、扇区数一致、文字匹配排序，也考虑同值记录的其他盘片出处。失败 entry 默认不列，显式 `--include-failed` 才列。

仅 `--import ID` 或网页明确点击导入才写预设库。继续走 `presets.import_file` 的校验及换算，保留 id、原帖、作者、日期、结果、可信度、来源版本和“不是 DP 测的，这批盘还没确认，只当起点”。导入后的 `fit.calibrated` 仍为 false，外来实测范围只记在来源中，未冒充本机测量。既有几何兼容门槛继续生效。

## 网页位置和需要人工审查的选择

传真机第一栏顶部增加“社区提示”，沿用现有报纸文字、分隔线、按钮和主题；显示日期/总数/联网、上次的或程序自带，按 CD/DVD/BD 浏览。记录折叠展开后可看数值、结果及各原帖，导入是次要按钮。失败复用报告可能属于一个非失败的主记录，展开后仍按原出处写清，不掩盖失败。

新作品页只在原来的光盘帮助文字下面添加一段提示。识别盘与记录同 MID 或同扇区数才显示；默认排除失败 entry，最多列三条原帖链接，其余提示去传真机。没有改变已有选择、光盘识别、标定文案和进入设计页的流程，也没有自动导入。

请审查者决定是否保留目前的**传真机第一栏顶部、折叠记录、选盘帮助行及三条链接上限**。目前是依现有样式实现的可审查位置，没有替用户作新的视觉方向决定。1440px 两种主题和 390px 传真布局已做浏览器检查；新作品页的实际截图位于下述目录。未做人工外观批准。

## 验收

所有测试均在本地/模拟环境进行，没有连接真实光驱或刻盘。运行前设置 `TEMP`、`TMP=F:/dp-dev-tmp/community`，pytest 使用 `-n 2`。开跑和全量 Node 前 D 盘约 40.7 GB、F 盘约 20–22 GB，均高于 5 GB。

| 命令/检查 | 结果 |
| --- | --- |
| `python -X utf8 -m pytest -n 2 tests/test_community.py tests/test_community_feed.py tests/test_community_http.py tests/test_news.py tests/test_presets.py tests/test_dis_pitch.py tests/test_gui_handshake.py -q --basetemp=F:/dp-dev-tmp/community/pytest-acceptance` | 159 passed，8 subtests passed |
| 最后修订出处后，重新跑 community、feed、HTTP 三个模块 | 29 passed |
| 增加 Windows 打包阶段测试后，跑 feed 与 gui_handshake | 27 passed，8 subtests passed；包含新增 Windows 源码复制校验、wheel 内文件字节一致检查 |
| `tests/` 下全部 `test_*.mjs`，逐个 `node` 执行 | 52 个文件全部通过，详见 `F:/dp-dev-tmp/community/node-results.json` 和 `node-*.log` |
| 最后增加展开数值不溢出检查后，重跑 `node tests/test_faxnews_browser.mjs` | 3 个视口/主题场景全部通过 |
| `python -X utf8 -m discprobe selftest` | exit 0，`all checks passed`；日志 `F:/dp-dev-tmp/community/selftest.log` |
| `python -X utf8 tools/build_community_feed.py --check` | 163 entries，两份文件一致，可重复生成 |
| 数据 id、数值、GitHub HTTPS 链接及字段检查 | 通过；不完整记录留在 skipped |
| `git diff --check`、中文 UTF-8 检查 | 通过；应含中文的改动文件均有非 ASCII 字符，无连续三个问号的损坏迹象 |

初次测试暴露的测试问题已修正：超大字节串不再用作 pytest 用例名称（会超过 Windows 环境变量长度）；新作品页异步返回使用等待条件；浏览器 mock 明确允许新增的只读社区请求；失败记录断言只检查主记录结果，避免误把保留的失败复用证据当作筛选失效。没有放松生产数据校验。

截图：`F:/dp-dev-tmp/community/fax-shots/`、`disc-shots/`、`review-shots/`、`own-shots/`。测试产生的工作树外观证据、作品夹和 editor 证据已可逆地移到 F 盘的 `generated-*` 目录，工作树没有留下这些测试产物。自动审核拒绝了合并执行的递归清理命令，未返回更具体原因；因此未删除成功测试的临时目录，仍保留在 F 盘，日志、截图和失败现场也全部保留。

## 未测及边界

没有重新构建完整 Windows 内置 Python 发布 ZIP；测试实际执行了 `build_winpack.copy_source(worktree=True)` 并核实社区模块、网页模块和回退数据会进入 Windows 源码打包阶段，wheel 则实际构建并检查内容。没有发布线上数据、推送或合并，远端 main 目前不会因本分支发生变化。

附件图片/视频/ZIP 没有读取，图中才有的完整值、仅称成功而未贴最终数值的报告没有补成预设。相同 MID、容量或型号只表示可以参考，不构成这批盘几何匹配或 DP 实测。界面位置/外观请人工复核，其余没有需要用户先回答才能运行的事项。

---

# 标定空白盘容量（blank-capacity-1201）

工作分支 `codex/blank-capacity-1201`，基点 `1e23c85`。

## 复现与根因

- Disc Lab 的 X: 虚拟光驱检测到这批空白盘有 **2,298,496** 扇区。网页确认并刻出 **2,252,512** 扇区的测量盘，完成标定，换一张同批空白盘刻检查盘。进入拍照后分别直接上传和重开页面再上传。旧网页两条路径都得到两张一致的照片，点“采用结果”都出现手填容量框。重开对照把基点的 `calibrate.js` 和 `flow-navigation.js` 按原路径提供给同一个测试，核心和 Disc Lab 保持相同。
- 测量任务的 `args.sectors` 已经携带空白盘容量。核心将它连同 `capacity_source` 写入该次测量的 `calibration.json`，盘库 API 返回 `capacity_sectors`。检查盘刻完后，网页用进标定时的盘库条目新建拍照流程，漏带当次容量。重开时的快照也缺这项，恢复只按旧条目 ID 找盘，未按测量路径找容量。
- 换批预检的浏览器复现中，盘报告只有 `sectors`，旧代码传给测量任务的容量变为 `undefined`。若报告两项都缺，旧赋值也会清掉已知值。容量读取步骤中按“上一步”清空的是本次取消的换盘读取，与页面重开无关。

## 按提交交付

- `393f09d` 保存检查盘转入拍照时的空白盘容量，按同一次测量的几何路径匹配盘库容量。导航快照保留容量、检查盘号与刻录来源，重开时恢复。换批预检按有效的 `capacity_sectors`、空白盘的 `sectors`、已知容量依次回退。
- 同一提交为测量前和拍照后的手填入口加了盘种常见值按钮与中英说明。DVD-R 的 2,297,888 来源于 `presets/catalogue.json` 的 MCC 02RG20，DVD+R 的 2,295,104 来源于 `discprobe/rings.py` 的 `DVD_PLUS_R_SECTORS`，80 分钟 CD-R 的 359,849 来源于 `discprobe/cd.py` 的 `CAPACITY`。说明优先读同批空白盘。DVD 镜像确实占满盘时，可用文件字节数除以 2048。
- 同一提交新增端到端采用及换批、手填按钮的浏览器回归。测试对本地只读轮询连接中断加一次重试。初跑超时后，Windows 子进程持有镜像，旧 Lab 目录曾短暂滞留到下一场景启动。已清理自己的目录，并让测试先结束服务进程树再清理。最终的 Lab 验收逐场景顺序执行。

## 验收

浏览器使用 `chrome-headless-shell`。临时目录和日志位于 `C:/dp-rel/tmp/blank-capacity-1201/`。

| 命令 | 结果 |
| --- | --- |
| 基点网页的 `node tests/test_reshoot_browser.mjs --capacity --same-page`，以及 `node C:/dp-rel/tmp/blank-capacity-1201/baseline-run/test_reshoot_browser.mjs --capacity --reopen` | 两条路径各有 2 张照片一致，各触发手填框，均按预期失败。见 `red-lab/capacity-same-page.log` 与 `red-reopen-proof/capacity-reopen.log`。 |
| `node tests/test_reshoot_browser.mjs --capacity` | 2 个场景通过。保存的 `preset.totalSectors` 均为 2,298,496，未出现手填框，照片记录的检查盘号与刻录号一致。见 `verified-lab/capacity-same-page.log` 与 `verified-lab/capacity-reopen.log`。 |
| `node tests/test_reshoot_browser.mjs --reshoot-only` | 原有 2 个场景通过，共 8 张界面截图、1 张对齐箭头预览。两次后续出图都采用了 DVD 照片修正，见 `verified-lab/reshoot-evidence.json`。 |
| `node --test` 运行 `tests/test_photo_wire_browser.mjs`、`tests/test_shelf_nav_browser.mjs`、`tests/test_flow_navigation_browser.mjs`、`tests/test_web_retry_browser.mjs` | 4 个文件均通过。换批覆盖只报 `sectors` 和容量两项都缺两种响应。手填按钮覆盖 DVD-R、DVD+R 和 CD-R。 |
| 分别用 `node` 运行 `tests/test_burn_cancel_browser.mjs`、`tests/test_reread_browser.mjs`、`tests/test_rw_discs_browser.mjs`、`tests/test_running_job_browser.mjs` | 全部退出 0。前三个分别通过 32、7、18 项检查。任务恢复通过重开、打开新标签页、回到几何及完成测量的检查。 |
| `python -X utf8 -B -m pytest -n 2 "--ignore-glob=*b[l]ind*" --basetemp C:/dp-rel/tmp/blank-capacity-1201/pytest-final -o cache_dir=C:/dp-rel/tmp/blank-capacity-1201/pytest-cache tests/test_webui.py tests/test_troubleshoot.py` | 44 项通过。受改动影响的故障排查引用行号为 0。 |

已有核心在导出 DIS 预设时校验自动 DVD 照片证据，并返回 `not_cd`。原有重拍测试单独验证后续出图采用了该证据。新增测试按这两个步骤各自的结果做断言。

## 核心配合、未测与待决定事项

现有测量记录和盘库 API 已提供所需容量，修复通过网页完成。真实光驱未测。手填入口用浏览器 API 夹具验证。没有待决定事项。

STATUS: DONE

---

# 黑白填充、灯下视图与窄屏编辑器（editor-bw-1201）

工作分支 `codex/editor-bw-1201`，基点 `a58ee13`。

## 按提交交付

`a0a22d3` 完成三项改动及回归测试。

- 黑白作品有有效选区时，在选区工具条显示「填深色」「填浅色」。没有选区时，在所选可编辑图层的属性条提供相同按钮。两处都复用手动填充的材质槽位、历史记录及保存路径，手机和拍摄高度可以留空。「高级 · 手动配色」仍开放，并可从全部材质选到浅色背景。
- 生成文件前，网页调用 `burnDocument` 将材质映射为实际深浅纹理。原来的灯下 worker 收的是未转换的作品，所以同一处会继续按彩色纹理显示。黑白的编辑器灯下视图和生成前预览现在都传入转换后的作品，CPU 和 WebGPU 共用这份输入。在生成前切换实验纹理时，会重建灯下渲染器并更新模式标注。核心生成和光学表均沿用原实现。
- 窄屏工具列从画布顶部开始，可在矮窗口内纵向滚动。390 × 844 的英文界面实点验证了整个手形按钮、图层填充和选区填充，并核对页面无横向溢出。桌面上的工具列仍沿用原定位。

## 截图

截图使用同一张剪影和同一套本地浏览器夹具。中文灯下两张均在生成前拍摄，同一选区保留了手动彩色填充，以检查黑白映射。

| 场景 | 改前 | 改后 |
| --- | --- | --- |
| 中文 1440 × 900，选区入口 | [手动配色](<C:/dp-rel/tmp/editor-bw-1201/shots/before-zh-1440-selection.png>) | [深浅按钮](<C:/dp-rel/tmp/editor-bw-1201/shots/after-zh-1440-selection.png>) |
| 中文 1440 × 900，灯下视图 | [彩色材质](<C:/dp-rel/tmp/editor-bw-1201/shots/before-zh-1440-lamp.png>) | [实际深浅纹理及黑白标注](<C:/dp-rel/tmp/editor-bw-1201/shots/after-zh-1440-lamp.png>) |
| 英文 390 × 844，选中图层 | [手形按钮露出一部分](<C:/dp-rel/tmp/editor-bw-1201/shots/before-en-390-editor.png>) | [手形按钮完整及图层填充](<C:/dp-rel/tmp/editor-bw-1201/shots/after-en-390-editor.png>) |

英文窄屏还留了一张选区填充截图。[选区工具条](<C:/dp-rel/tmp/editor-bw-1201/shots/after-en-390-selection.png>)

## 逐字节对照

`node tests/test_design_export.mjs` 从同一份作品分别走直达和手动填充，给图层填深色、给环形选区填浅色。将两路随机生成的填充 ID 固定后，对比作品 JSON 以及发送至 `/api/compose` 的 UTF-8 请求体。两份 JSON 均逐字节相同。另断言成图中图层和选区分别使用深、浅纹理。

| 盘种 | 核心请求体 | 两路共同的 SHA-256 | 实际纹理（浅 / 深） |
| --- | ---: | --- | --- |
| DVD | 5,504 字节 | `d70d22f3a968af3f421664f6ed6b1831d0df278c0250c2ca1515d08caf2efa2e` | `B9` / `A5` |
| CD | 5,503 字节 | `32dfef80b847838cb01f542a59f88132ec2214cba379060d8e6d8ab7630b035b` | `AA` / `0D` |
| BD | 5,503 字节 | `11f83063512a7d8d9159773c887c91151ab58a6eb0555d34d80317824f964f15` | `B9` / `A5` |

## 测试

`TEMP`、`TMP` 和 pytest 临时目录均在 `C:/dp-rel/tmp/editor-bw-1201/` 下。检查时 C、D 盘最低分别有 14.48、3.64 GiB 空闲。浏览器测试使用 `chrome-headless-shell`。

| 命令 | 结果 |
| --- | --- |
| `python -X utf8 -B -m pytest -n 2 -p no:cacheprovider --basetemp=C:/dp-rel/tmp/editor-bw-1201/pytest "--ignore-glob=*b[l]ind*" tests/test_editor_ops.py tests/test_troubleshoot.py tests/test_lamp_optics.py` | 122 项通过。故障排查数据没有引用本卡修改的文件，无须迁移引用行号。 |
| 分别用 `node` 运行 `tests/test_editor.mjs`、`tests/test_editor_materials.mjs`、`tests/test_design_export.mjs`、`tests/test_web_limits.mjs` | 4 个文件退出 0，网页限制套件 13 项通过。 |
| 分别用 `node` 运行 `tests/test_editor_w245_browser.mjs`、`tests/test_editor_desk_browser.mjs`、`tests/test_editor_fit_browser.mjs`、`tests/test_editor_texlib_browser.mjs`、`tests/test_narrow_en_browser.mjs` | 5 个文件退出 0。W245 通过 18 项，桌面通过 35 项，Fit 记录 224 次测量，材质库及彩色图无运行时错误，3 个英文窄屏流程的主操作可达。 |
| `node tests/test_editor_bw_browser.mjs` | 退出 0。实点手形和深浅按钮，验证无机位填充、手动浅色材质、撤销、CPU 细采样及实验纹理来回切换。 |
| 分别用 `node` 运行 `tests/test_editor_lamp.mjs`、`tests/test_lamp_gpu.mjs`、`tests/test_lamp_gpu_browser.mjs` | 3 个文件退出 0。SwiftShader 和 CPU 的 10 个渲染对照均通过。黑白环带对照每通道最大差 1，99.9% 分位差 0，透明度与曝光一致。另收到 16 个 WebGPU worker 帧，覆盖预览和细采样。 |
| `git diff --check`、UTF-8 中文检查 | 通过。应含中文的改动文件均有汉字，未发现连续四个问号。 |

## 待人工判断与未测

- 窄屏选区条会在长英文按钮名下折行并占用部分画布。已核对画布、手形和填充按钮可用。按钮分组、折行和默认右栏是否需要调整，请网页会话结合截图判断。
- A5/B9 下的盘面仍会在斜照时出现衍射彩虹，黑白标注描述刻入的纹理模式。CD 缺少灯下光学模型，在编辑器和预览中提示暂不可用。
- 实盘颜色、硬件 GPU 和整盘 ISO 未测。本轮使用本地夹具，未连接光驱、刻盘或上传。提交只在本卡分支，未推送、合并或切换分支。

STATUS: DONE
