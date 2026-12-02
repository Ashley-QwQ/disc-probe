# 手册与实际行为对照

分支 `codex/manual-drift-1201`，基点 `616d2e8`。查了中英手册、两份主 README、Linux 安装、`skills/` 中唯一的 disc-colour 技能和两份 Disc Lab README。根目录的中文 README 是 `README.md`。也更新了手册关联的两份光栅卡说明。

## 提交

| 提交 | 改动 |
| --- | --- |
| `f0fc28a` | 对齐中英手册的测量、照片、刻图和网页流程，补光栅卡的编辑器入口 |
| `4c720d6` | 更新中英 README 的快速入口和刻录说明，调整 Linux 安装和本机离线启动示例 |
| `1e9ac4c` | 彩色 DVD 技能先使用自动范围，有缺段时按原盘、原光驱尝试续测 |
| `d28c18c` | 更新 Disc Lab 配套版本，修正读取虚拟盘的 JSON 示例和照片工作进程数 |

## 对照表

| 文档 | 位置 | 原来写的 | 实际情况 | 怎么改的 |
| --- | --- | --- | --- | --- |
| 中英手册 | `geo` 用法 | 中文仍写 3%–85%，续测只在英文 | DVD 和数据 CD 自动从 1%–98% 选点，可补 12 次或 120 秒，默认留一法 | 对齐自动范围、速度、留一法、`--resume`、中断检查点和逐行 JSON |
| 中英手册 | 读不出的半径带 | 缺跳过半径带的入口 | 网页可「跳过这几段重测」，CLI 用可重复的 `--skip-mm`，插值需两侧有读数 | 补按钮、用法、互斥选项和出图限制 |
| 中英手册 | DVD 读取完成偏移 | 中文本节有连续问号，英文只列 GH70N 和 GUE0N | 驱动表精确匹配固件，GT32N 1.00 用 16，依据为六张照片 | 恢复中文并同步三种型号、证据局限及离线重拟合行为 |
| 中英手册 | 模拟驱动器 | 只有模型说明和自检 | `info`、`timing`、`geo` 要用 `--sim cav`，单独给 `--drive SIM` 会被拒绝 | 补三个实跑过的模拟示例 |
| 中英手册、主 README | 安全、向导 | 泛称程序只读或不会刻盘 | 测量走 SCSI 白名单，刻录、擦除走独立路径，`burn` 需要 `--yes-write` | 按入口说明行为，保留刻录确认要求 |
| 中英手册 | 烧录检查、DVD 盘号和起步预设 | 盘号和几何默认值已有记录，批次闸门、起步预设主要在英文 | 有 MID 核对、`stamp-preview --number`、`burn --stamp-number --disc-number` 以及 DVD 起步预设 | 对齐中文批次闸门和起步入口，保留预览、位置选项与刻印步骤 |
| 中英手册、主 README | DVD 检查盘、CD 标靶盘 | 主入口只写 DVD 手机照片，手册 CD 主要写 DIS 和网格盘 | 网页也能校准数据 CD，采用规则要求可读照片有唯一最大共识组，组内至少两个不同角度 | 补盘号、局域网与电脑添加入口、重拍、跳过、DVD 刻录记录恢复 |
| 中英手册、光栅卡说明、主 README | 编辑器 | 光栅卡说明只从 CLI 开始 | 可用「编组」→「组效果」→「光栅」，只能用 DVD，每件一个组，2–3 张图，暂不带随盘文件 | 写入中英网页步骤和 CLI 说明入口 |
| 中英手册、disc-colour 技能 | 彩色和设计数组 | 手册数组只写 6000 × 6000，技能直接给固定 LBA 范围 | 可用 20、10、5 µm 三档，彩色数据要保留纹理顺序，测量默认自动选点 | 补预览、合成、镜像、机位及格距说明，更新技能的自动测量示例 |
| 中英手册、主 README | 盘库、传真机和社区 | 盘库命令只在英文，传真机和社区没有主手册入口 | 盘库可以补测、导出与撤销，传真有缓存及样张，社区导入需显式请求 | 对齐盘库命令，补传真机和社区的主要入口 |
| 中英手册 | 环境变量表 | 主要列终端变量和留一法开关 | 还有并行、工作区、纹理和彩色数据、传真源与离线网页开关 | 补常用项和优先级，内部与试验变量见下表 |
| 英文 README | CD 和手动使用链接 | 英文链接用了中文锚点 | 英文手册有对应英文标题 | 修正锚点和语言说明 |
| `INSTALL-linux.md` | wheel、离线启动 | 前台网页放在自检前，示例 wheel 写成固定发布名 | 网页前台阻塞，离线设计可用 `--no-drives`，每个发布版有对应 wheel | 自检放在启动前，给出关闭方式及换用实际文件名的方法 |
| Disc Lab 中英 README | 安装、JSON、照片 | 要求 0.1.2.1，读盘示例未放虚拟盘，照片示例用三个工作进程 | 当前配套为 1.0.0.0-alpha，发布构建重写版本，盒中盘需要先放入虚拟托盘 | 对齐版本，加 `tray`，照片示例用两个工作进程 |

## 实际入口

主解析器有 56 个一级命令。包含子操作共 79 条路径，另有独立的 `completion`。

- 引导、诊断和服务：`menu`、`guide`、`tutorial`、`troubleshoot`、`version`、`selftest`、`webui`、`diagnose`。
- 读盘和标定：`list`、`info`、`disc`、`swap`、`checkburn`、`whois`、`timing`、`geo`、`results`、`reread`、`calibrate`、`starter`。
- 镜像、设计和写盘：`random`、`label`、`compose`、`colour-design`、`gratingcard`、`textures`、`files-layout`、`edit`、`image`、`simulate`、`tiles`、`beacons`、`rings`、`calib`、`spokes`、`calibdisc`、`checkdisc`、`stamp-preview`、`burn`、`erase`。
- 图像读数和导出：`photo`、`gridscan`、`curve-edit`、`correction`、`tilescan`、`ringscan`、`calscan`、`scan`、`template`、`disexport`、`cdprobe`。
- 本地资料与新闻：`works`、`library`、`presets`、`news`、`community`。
- 子操作：`webui status/stop`，`textures find/show`，`presets import/export`，`library list/show/delete/restore/trash`，`works list/show/new/save/rename/duplicate/delete/restore/export/import/mark/after-burn`。
- Disc Lab：`box`、`faults`、`tray`、`dp`、`env`、`loop`、`poses`、`photos`、`score`、`web`、`upload`、`tui`、`practice`、`status`、`step`、`swap`、`desk`、`drive`。打包另用 `python -m disclab.package`。

从 `os.environ`、`getenv` 及其别名、常量追到的变量如下。

| 用途 | 变量 |
| --- | --- |
| CLI 显示和教程 | `DISCPROBE_PLAIN`、`DISCPROBE_LANG`、`DISCPROBE_NO_ANIMATION`、`DISCPROBE_UNICODE`、`DISCPROBE_NO_TUTORIAL` |
| 计算和本地文件 | `DISCPROBE_GEO_REFINE`、`DISCPROBE_WORKERS`、`DISCPROBE_HOME`、`DISCPROBE_TEXLIB`、`DISCPROBE_COLOUR_TABLE`、`DISCPROBE_COLOUR_MATERIALS` |
| 传真和离线设计 | `DISCPROBE_NEWS_SOURCES`、`DISC_PROBE_NO_DRIVES`（拼法不同）；`DISCPROBE_FAX_ORIGINS` 仅留在旧兼容解析器，当前服务不使用它 |
| 网页事件和问答 | `DISCPROBE_EVENTS`、`DISCPROBE_ANSWERS`、`DISCPROBE_ASK_TIMEOUT`、`DISCPROBE_JOB` |
| 子进程和记录 | `DISCPROBE_BURN_CANCEL`、`DISCPROBE_BURN_EXPECTED_MID`、`DISCPROBE_EXPECTED_DISC`、`DISCPROBE_PARENT_DRIVE_LEASE`、`DISCPROBE_MEASUREMENT_PARENT`、`DISCPROBE_MEASUREMENT_BURN`、`DISCPROBE_IMAGE_WORK_DESIGN`、`DISCPROBE_DISCLAB` |
| 照片候选读法 | `DISCPROBE_PCAL_CANDIDATE=1` 才启用五项候选规则；默认仍为封存的 v1，本卡没改默认 |
| 测试输入或输出 | `DISCPROBE_TEST_TMP`、`DISCPROBE_SEALED_PHOTOS`、`DISCPROBE_COLOUR_EVIDENCE`、`DISCPROBE_EDITOR_TEST_EVIDENCE` |

网页按源码文案核对。大厅入口取自 `index.html`，标定动作来自 `calibrate.js` 和 `guidance.mjs`，图片工作台来自 `newplan.js` 和 `design.js`，照片和传真分别看 `photocal.js`、`faxnews.js`。

| 流程 | 主要按钮或字段 |
| --- | --- |
| 大厅 | 「新作品」/ **New work**、「盘库」/ **Discs**、「预设导入导出」/ **Presets**、「退出」/ **Quit** |
| 标定和盘库 | 「标定新的一批盘」/ **Calibrate a new batch**、「补测空档」/ **Measure missing radii**、「从中断处续测」/ **Resume measurement**、「跳过这几段重测」/ **Measure again, skipping these radii**、「导出 DIS 预设」/ **Export DIS preset** |
| 编辑 | 「下一步：放进图片」/ **Next: add a picture**、「下载模板」/ **Download template**、「导入模板作品」/ **Import template artwork**、「编组」/ **Group**、「组效果」/ **Group effect**、「光栅」/ **Grating** |
| 照片 | 「刻检查盘 / 拍照校准」/ **Burn a check disc / calibrate with photos**、「拍照校准」/ **Calibrate with photos**、「检查盘号」/ **Check disc number**、「标靶盘号」/ **Target disc number**、「从电脑添加照片」/ **Add a photo from this computer** |
| 传真和社区 | 「新闻传真机」/ **News fax**、「关于这台传真机」/ **About this fax**、「数据源地址」/ **Source address** |

## 验收

- 帮助共 183 次，退出码全部为 0。包括默认主帮助、主帮助和 79 条解析器路径各跑一次 `--lang zh` 和 `--lang en`，`completion --help` 的两种语言，Disc Lab 主帮助和 18 个子命令，以及 `disclab.package --help`。输出在 `C:/dp-rel/tmp/manual-drift/help/`，独立补全和打包帮助另在会话日志。
- 文档静态检查从代码围栏识别到 136 条核心 CLI 示例、232 处长选项，选项均在对应解析器里。有中文的五份已改文档均有中文字符、无连续四个问号，`git diff 616d2e8..HEAD --check` 通过。
- 示例共 52 次尝试，45 次退出 0，7 次初次尝试被拒绝或夹具不符。四条单用 `--drive SIM` 的尝试被拒绝，改用 `--sim cav` 后读盘示例通过。两条拿辐条绘图稿当扫描的尝试找不到盘缘，换成带盘缘的合成扫描后通过。第一次 `geo_polyfit` 的夹具只有摘要，补上同批 `targets.csv` 后拟合与导出通过。命令、输出和夹具用法在 `C:/dp-rel/tmp/manual-drift/logs/` 以及同目录下的 `smoke.py`、`followup.py`、`small_examples.py`、`lab-tray.py`。
- 通过的代表性示例包括 `info/timing/geo --sim cav`、`geo --sim cav --skip-mm 40-41`、`geo --reapply`、`disexport`、`diagnose`、`spokes`、`scan`、`cdprobe`、`simulate`、`template --grid 10`、两种手机的 `colour-design`、`compose`、摆放纸生成、`photo --list-burns`、CD 随机镜像和 1024 扇区 DVD 随机镜像。Disc Lab 的 `box` → `tray` → `dp --json -- info` 及 `tui --quick --lang en` 在单个临时实验目录中通过，实验目录已清理。
- 针对性 Python 一轮，153 通过、1 跳过、1 条警告，用时 56.00 秒。跳过项缺原始封存照片，已保存读数的复现通过。警告来自手动照片对齐测试的空切片均值。
- 相关 Node 一轮，7 通过、0 失败、0 跳过。网页文案从源码读取，没启动浏览器。

```powershell
python -X utf8 -B -m pytest -p xdist -n 2 '--ignore-glob=*b[l]ind*' --basetemp C:/dp-rel/tmp/manual-drift/pytest tests/test_read_completion.py tests/test_discstamp.py tests/test_photo.py tests/test_community.py tests/test_start_linux.py tests/test_webui_grating.py tests/test_along_track_preset.py tests/test_geo_coverage.py::test_only_bracketed_explicitly_skipped_gaps_allow_interpolation tests/test_geo_coverage.py::test_simulated_bad_bands_can_be_skipped_without_claiming_measured_coverage
node --test --test-concurrency=2 tests/test_geo_progress.mjs tests/test_geo_unsteady.mjs tests/test_photocal.mjs tests/test_photo_wire.mjs tests/test_along_track_stamp.mjs tests/test_faxnews_data.mjs tests/test_community.mjs
```

未找到专门逐条校验这些手册命令的仓库测试。上面包含中文帮助、启动器和相关功能的现有测试，并另做了文档命令静态检查。临时文件、`TEMP`、`TMP` 及 pytest 基础目录均指向本卡的 C 盘目录。

## 未测与待决定

- 开始时 C、D 盘约余 11.56 GB、6.29 GB。后续大示例的磁盘检查至少一盘低于 3 GiB，中止后续大例程，检查器未记录是哪一盘。空间恢复后只补跑了小示例。完整 `selftest`、整盘 DVD 镜像、彩色和光栅整盘 ISO、整盘盘号预览、Disc Lab 的完整几何和照片循环均未测。盘号、照片读数、社区和光栅请求有相关单元测试。
- `ringscan`、`calscan` 与第二张精修镜像缺合适的扫描和整盘夹具，未测。便携包运行、实际 Linux 安装、浏览器和手机上传、传真与社区远端下载未测。未使用实盘、真实光驱、刻录或擦除设备。
- 需要维护者决定是否把新手册链接指向的光栅、传真和彩色专题附入便携包，或让离线包的链接指向发布资料。现有便携包来源清单只明确收入两本手册和 API 版控文档。另需决定 GT32N 1.00 的 16 扇区约定何时算实盘验证完成，以及照片候选读法何时可以替换默认 v1。目前依据、范围和限制均照实记在报告或手册。

## 代码该改

- 顶层帮助仍说 “Drive commands only read”，而 `burn`、`erase` 和带镜像的 `calibrate` 有写盘路径。顶层分组也没列这些命令，以及 `news`、`community`、`library`、`presets`、`starter` 等入口。宜说明独立写入路径并让用户从主帮助找到常用命令。
- `--lang zh` 下，`presets import/export` 和 `textures find/show` 的帮助全英文。其余帮助有中文也可能夹英文。建议让本地化覆盖嵌套解析器。
- `image --help` 的 `--media` 说明提到 BD，实际只接受 DVD、CD。反过来 `geo` 的命令简介只写 DVD、CD，选项确实接受 BD。
- 刻印预览用 `--number`，写入用 `--stamp-number --disc-number`。可考虑兼容别名或互相链接帮助。跳过半径带在 `geo` 用 `--skip-mm`，在 `calibrate` 用 `--skip-unreadable` 配合 `--avoid-mm`，帮助可给出两条路径的对应关系。

STATUS: DONE
