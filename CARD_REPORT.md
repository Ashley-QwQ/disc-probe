# 网页核心报错 · web-errors-1201

基点为 `a58ee13`，工作分支为 `codex/web-errors-1201`。

## 提交

- `386e14f` 加入桌面网页共用报错说明。HTTP 错误、任务错误事件、停止原因和日志保留原文。现有提示位置显示中英文说明和下一步，原文放在可展开的「详情」。双语核心报错按界面语言取对应一半。
- 同一提交接入各桌面调用，复用离线排障搜索，修正 13 处排障引用，增加双语规则和浏览器测试。移动端拍照页的显示见下表。
- 本报告单独提交。提交均在上述分支，未推送或合并。

## 显示位置盘点

「基点显示」按代码追踪。带截图的三项也用同一组 HTTP mock 在基点复现。错误原文列为该路径实际能收到的例子，静态扫描的其余候选在文末。

| 页面或操作 | 调用处和核心来源 | 核心原文 | 基点显示 |
| --- | --- | --- | --- |
| 设计，导入全盘模板或图层 | `design.js` 导入图片 → `/api/template-preview`；`template_grid.py` | `expected a 6000, 12000 or 24000 px square PNG`、`could not read template PNG: …` | 原样弹提示。ICC 转换有独立的「使用原图」回退。 |
| 设计，保存作品及出图前自动存库 | `design.js` 的 `saveToWorks`、`workForISO` → `/api/works`；`works_http.py`、`works.py` | `invalid work name`、`another window changed this work`、`invalid discdesign document` | 保存提示直接附原文。自动存库失败后，预览再显示「生成失败。」。 |
| 预览，合成及生成刻录文件 | `design.js` 的 `makeBurnFile` → `/api/state`、`/api/compose`、`/api/design`、`/api/run`；`editor_ops.py`、`editor_pattern.py`、`editor_colour.py`、`webui.py` | `invalid effect`、`at most 256 selections and 1024 assignments`、`size/pitch out of range`、`mask grid`、`unknown assignment target`、`this action has no Blu-ray path`、`job I/O failed` | 中文 `localImageError` 丢掉纯英文原因，往往只剩「生成失败。」。英文显示核心措辞。 |
| 预览，找回生成、任务失败和出图自检 | `preview.js` 的 `imageStatus` → `/api/image-job`；`design.js` 接收 SSE 的 `error`、`log`、`done` 并查询 `/api/iso`；`__main__.py`、`image_output.py` | `EXTRAPOLATION: …`、`This geo result measured an audio track burned by DiscImageStudio…`、`镜像未通过自检。请重新生成镜像。 / The image failed verification. Regenerate it.` | 多数纯英文失败在中文生成时消失。外推有专用提示。找回任务和 ISO 查询也可能只剩通用句。 |
| 预览，光栅卡和检查盘 | `design.js` 的 `makeGratingFile`、`makeCheckFile` → `/api/grating-picture`、`/api/run`、`/api/iso`；`gratingcard.py`、`webui.py` | `invalid titles`、`No picture overlaps the writable ring.`、`The check disc is for DVD only; CD and Blu-ray are not supported yet.` | 光栅卡英文原因可能被删或替换成升级提示。检查盘可见原文或「生成失败。」前缀。 |
| 随盘文件，核对、确认及出图 | `design/disc-files.mjs` → `/api/files-layout`、`/api/files-authorize`；`design.js` → `/api/run`；`discfiles_api.py`、`discfiles.py` | `files margin must be 0 <= X < 1 (inner placement requires 0)`、`Invalid Joliet filename: …`、`files changed; review and confirm the files list again` | 布局和确认原样显示。出图时中文可能吞掉英文原因。 |
| 设计，模板下载 | `design/template-download.mjs` → `/api/template`；`webui.py`、`template.py`、`template_grid.py` | `Template export: sectors exceed this batch capacity`、`template geometry must be a file inside the workspace` | 容量超过时已有中英提示可带批次和数值。其他失败原样弹提示。 |
| 刻录、标定，写入前检查 | `burn.js` 的 `recheckBurn`、`calibrate.js` 的 `refreshBurnInspection` → `/api/burn-check`；`webui.py`、`burn_gate.py`、`drive_lock.py` | `not an ISO in iso/`、`This drive is in use by another window or command`、`gate.code=other_batch`、`gate.detail` | HTTP 错误通常带原文和通用复查建议。已有双语介质门会说明换盘、等待或批次确认。驱动原文可能直接跟在门控提示中。 |
| 刻录、标定，确认、擦除、写入、停写及回读 | `burn-preflight.js`、`design.js`、`burn.js`、`calibrate.js` → `/api/burn-token`、`/api/run`、取消及 `burn_result`；`webui.py`、`burner.py`、`calibrate.py` | `valid burn token required`、`burn token does not match the action, drive, media or ISO`、`invalid write speed (multiples of 1x)`、`the burn did not finish` | 已有回读报告和停写恢复文案。部分失败在正文拼原文，取消请求失败也可能只显示通用提示。 |
| 刻后报告、检查单和保存观察 | `afterburn.js`、`checkburn.js` → `/api/works/…/after-burn/checkburn`、保存刻后记录；`works_http.py`、`works.py` | `burn record not found`、`invalid checkburn request`、`no measurement linked to this burn` | 中文或英文失败前缀加核心原文。保存的检查项目已有自身双语判定。后台预览缺失有单独空状态。 |
| 标定，识别、生成测量盘、计时、测几何、续测和保存 | `calibrate.js` 的 `realJob`、`realError`，`api.js` 跟随任务；`webui.py`、`calibrate.py`、`__main__.py`、`disexport.py` | `reads keep failing with medium errors (3/11/00)`、`--avoid-mm leaves no readable geo ranges longer than 64 sectors`、`recordable capacity is unknown; give --sectors …`、`no preset of … sectors fits …` | 有结构化恢复建议时照原建议显示。异常有时只有退出码，有时直接拼「检查光盘后重试」和英文。 |
| 标定，辅助修正 | `curve-edit.js` → `/api/run` 的 `curve-edit`；任务日志和独立验证结果 | `stale_automatic_result: reopen the editor`、`independent_error_exceeded`、`Job failed (1).` | 验证结果有专门文案和诊断。请求或任务异常直接拼在提示后。 |
| 电脑拍照，二维码、设备、上传以及读照片 | `calibrate.js`、`photocal.js` → `/api/phone-link`、`/api/phone-devices`、`/api/photos`、`/api/run`；`webui.py`、`photo.py` | `JPEG, PNG, HEIC or WebP required`、`invalid or expired photo token`、`this photo was already sent`、`photos must be a nonempty list of photo ids`、`invalid disc_id` | 上传失败可能只见 HTTP 状态，使用照片回调可能只有「操作未完成，请重试。」。其他位置拼原文或显示不可用。 |
| 电脑拍照，手动对齐和拒收照片 | `photocal.js`、`calibrate.js` → `/api/photo-alignment` 与照片结果；`photo.py` | `click the outermost ring at least five times`、`the registration changed; reopen manual alignment`、`unreadable_image`、`no_rim` | 接口错误直接显示英文，已知照片判定有双语重拍提示。未知拒绝原因原样跟在重拍文字后。 |
| 手机拍照，查询、上传、断开和读取状态 | `phone/index.html` 的 `api`、`problemFor`、`sendError` → token 下的 `/api/photos` 等 | `invalid or expired photo token`、`JPEG, PNG, HEIC or WebP required`、`this photo was already sent`，以及 HTTP 403/404/413/415 | 常见状态有双语提示和重试，其他上传拒绝会在「电脑没收下这张」后拼原文。按卡保留给手机页任务。 |
| 往期作品，加载、打开、修改、导入导出、读日志 | `pastworks.js`、`pastworks/works.mjs`、`lobby.js` → `/api/works`；`works.py`、`works_http.py` | `work not found`、`work id already exists`、`invalid work archive`、`ZIP or discdesign JSON required` | 加载失败只剩 HTTP 数字，打开失败可能只剩通用句。导入、出库、写入及日志错误多数附原文。 |
| 传真机，预设预检、导入、导出、安装 | `presetio.js` → `/api/presets`；`presets.py` | `preset file must be UTF-8 text <= 2 MiB`、`invalid JSON: …`、`selection contains a refused preset`、`radii must satisfy 0 < innerRadiusMm < outerRadiusMm` | 中文只译已有固定项和部分变量项，其余只说预设操作失败。英文可见原文。字段旁校验继续显示就地提示。 |
| 传真、社区，提示加载和导入 | `faxnews.js`、`community.mjs` → `/api/community`；`webui.py` | `unknown community ID`、`invalid community query`、`presets folder must stay inside workspace` | 加载可能只见 HTTP 状态。导入提示直接附核心原文。远端纸张和皮肤包解析是各自的提示。 |
| 大厅、盘库、退出、离线排障 | `index.html`、`guide.js` → `/api/state`、`/api/catalogue`、`/api/library`、`/api/quit`、`/api/troubleshoot` | `measurement_running`、`先等任务结束（…）。 / Wait for the current tasks to finish (…).`、`invalid session token`、`expected query and optional lang` | 正在测量有专用提示。其他失败在说明行、退出弹窗或搜索状态里显示通用句加原文，也可能只显示通用句。 |
| 网页终端、底部任务日志 | `terminal.js`、`floor-log.js` → `/api/run`、任务事件、回答和取消；`webui.py`、各命令 | `argument is not allowed`、`question is no longer pending`、`Job failed (1).`、日志末行 | 终端启动拒绝和退出码有旧摘要，命令日志原文可直接查看。摘要现用共用说明，终端及底部日志仍是原始记录。 |

## 覆盖及验收

- 规则表有 **59 类**，Node 为 **101 条消息样本**逐条检查两种语言、下一步和详情，另有 3 项检查未知原因、双语格式、结构化刻录门及日志原文。用明确列出的核心源码做静态扫描，共得到 393 条去重候选，其中 135 条被规则或双语格式识别，258 条见附录。这是源码样本统计，包含一些终端或兼容入口，不能当成 393 条网页复现结果。
- 10 个链接通过本机 `/api/troubleshoot` 所使用的离线检索指向现成条目。用两种语言分别查验这 10 个入口，共 20 次命中。排障数据保留 124 个条目，引用、手册锚点、45 条错误查询与 46 条症状查询通过 `tests/test_troubleshoot.py`。
- 同一套 Chrome Headless Shell fixture 在 `a58ee13` 和改后分别运行。设计走实际工作区、预览和 `/api/compose`。刻录页挂载后走实际只读检查调用。照片组件挂载实际页面，以模拟宿主调用 `/api/run`。三条固定错误在两种语言各跑一次。改后断言正文含原因、下一步，原文在「详情」关闭时隐去，点击展开后逐字相同。
- 原本三个 Node 测试用 VM 或 data URL 装载页面。接入新模块后，夹具需要提供模块引用或使用正常的模块导入。修正夹具后最终 **122 通过、0 失败**，包括上述浏览器测试。Python **5 通过、0 失败**。
- 开工时 C/D 剩余 20.54/3.91 GiB。大测试前检查通过，收尾时为 19.78/3.64 GiB。模拟运行没有创建镜像或 Disc Lab 目录。

### 命令

```powershell
$slot = 'C:/dp-rel/tmp/web-errors-1201'
$env:TEMP = $slot
$env:TMP = $slot
$env:DP_TEST_BROWSER = 'D:/20261001film/tools/browsers/chrome-headless-shell/win64-154.0.8037.57/chrome-headless-shell-win64/chrome-headless-shell.exe'
$env:WEB_ERRORS_SHOTS = "$slot/screenshots"
$env:WEB_ERRORS_BASELINE = '1'
node --test --test-concurrency=1 tests/test_web_errors_browser.mjs
Remove-Item Env:WEB_ERRORS_BASELINE
node --test --test-concurrency=1 tests/test_web_errors.mjs tests/test_web_errors_browser.mjs tests/test_web_guidance.mjs tests/test_design_export.mjs tests/test_template_download.mjs tests/test_burn_cancel.mjs tests/test_photocal.mjs tests/test_photo_wire.mjs tests/test_presetio.mjs tests/test_pastworks.mjs tests/test_pastworks_works.mjs tests/test_community.mjs tests/test_disc_files.mjs tests/test_burn_page.cjs tests/test_faxnews_data.mjs
python -X utf8 -B -m pytest -n 2 -ra --basetemp "$slot/pytest-final" -o "cache_dir=$slot/pytest-cache" "--ignore-glob=*b[l]ind*" tests/test_troubleshoot.py
```

### 前后截图

PNG 均为 1440 × 1000，保存在本卡的临时目录。改后截图已经展开详情。

| 操作和模拟核心原文 | 中文基点 | 中文改后 | 英文基点 | 英文改后 |
| --- | --- | --- | --- | --- |
| 生成刻录文件 · `invalid effect` | [基点](C:/dp-rel/tmp/web-errors-1201/screenshots/before-zh-generation.png) | [改后](C:/dp-rel/tmp/web-errors-1201/screenshots/after-zh-generation.png) | [基点](C:/dp-rel/tmp/web-errors-1201/screenshots/before-en-generation.png) | [改后](C:/dp-rel/tmp/web-errors-1201/screenshots/after-en-generation.png) |
| 刻录前检查 · `not an ISO in iso/` | [基点](C:/dp-rel/tmp/web-errors-1201/screenshots/before-zh-preflight.png) | [改后](C:/dp-rel/tmp/web-errors-1201/screenshots/after-zh-preflight.png) | [基点](C:/dp-rel/tmp/web-errors-1201/screenshots/before-en-preflight.png) | [改后](C:/dp-rel/tmp/web-errors-1201/screenshots/after-en-preflight.png) |
| 读取照片 · `photos must be a nonempty list of photo ids` | [基点](C:/dp-rel/tmp/web-errors-1201/screenshots/before-zh-photo.png) | [改后](C:/dp-rel/tmp/web-errors-1201/screenshots/after-zh-photo.png) | [基点](C:/dp-rel/tmp/web-errors-1201/screenshots/before-en-photo.png) | [改后](C:/dp-rel/tmp/web-errors-1201/screenshots/after-en-photo.png) |

## 未测和需要维护者决定的地方

- 未接真实光驱，未刻录、擦除或上传。手机 URL、真实手机摄像头及真实驱动返回的设备错误未测。浏览器截图使用 mock，盘形和驱动信息是测试数据。
- 部分能力探测或后台刷新保持原有降级路径。例如旧核心没有手机设备列表、恢复任务查询的暂时断线和新作品的预取失败。结构化判定继续显示该页面已有的判定文字，动态驱动、操作系统、解析器错误使用通用说明和原文详情。
- `photos must be a nonempty list of photo ids` 同时表示空、超限和不合法的类型。在核心补充更具体的错误码前，网页只能给 1–100 张的操作建议。`job I/O failed` 也同时涵盖文件读写和 Windows 子进程启动失败。
- `invalid write speed (multiples of 1x)` 的英文容易让人以为每个速度必须是整数。网页建议从驱动列表选较低速度或用默认速度。是否修正核心文案，由核心维护者决定。
- 是否要为 BD 增加独立的网页出图与标定流程，以及移动端如何展示失败详情，留给对应任务决定。此卡只接入错误显示，没有增加能力或改写核心消息。

## 未命中的核心原文

下列为对明确列出的核心文件做静态扫描的未命中项。`{…}` 表示模板里运行时替换的值。包括转发给网页终端的 CLI 参数错误和其他部分仅在特定分支可达的校验错误。没有静态原文的 `str(exc)`、操作系统错误、驱动错误和任意最后一行也会进详情。

<details>
<summary>展开原文清单</summary>

### `webui.py`

- `--completion-sectors is for DVD`
- `PNG, JPEG, WebP or BMP required`
- `Starter presets are for DVD only.`
- `Template export: {…}`
- `a saved geometry run is required`
- `action does not require a burn token`
- `address must be one of this computer's LAN addresses`
- `angles must be between -15 and 15 degrees`
- `answer requires id and boolean yes`
- `application/json required`
- `application/octet-stream required`
- `burn check requires a burn image`
- `burn is not implemented without an ISO; iso is required`
- `burn requires dvd or cd media`
- `burn token requires a POST request`
- `burn tokens can only be requested on the computer running the core`
- `calibration did not pass; complete the measurement before saving a preset`
- `cdprobe requires cd media`
- `choose one community ID`
- `choose picture or design`
- `choose two or three pictures`
- `could not read the drive: {…}`
- `curve-edit document is too large`
- `curve-edit needs a run, no drive, and an edit when saving`
- `design directory must stay inside the workspace`
- `drive busy`
- `drive is required`
- `edit_json must be a curve-edit object`
- `expected query and optional lang`
- `geo is required`
- `give one angle per picture`
- `image/png required`
- `invalid CD sector layout`
- `invalid axis`
- `invalid burn token request`
- `invalid centre`
- `invalid community flags`
- `invalid community query`
- `invalid curve-edit JSON`
- `invalid disc code`
- `invalid file placement`
- `invalid files confirmation`
- `invalid files layout hash`
- `invalid files margin`
- `invalid job cursor`
- `invalid lang`
- `invalid library id`
- `invalid library operation`
- `invalid media`
- `invalid path`
- `invalid picture id`
- `invalid preview request`
- `invalid run request`
- `invalid speed`
- `invalid starter source`
- `invalid stop request`
- `invalid width`
- `invalid work id`
- `invalid {…}`
- `job directory must stay inside the workspace`
- `no successful calibration result to acknowledge`
- `not an image job`
- `not found`
- `one Content-Length required`
- `only CDs are burned outside the core`
- `output is required when saving a photo result`
- `output must be an ISO in iso/`
- `path must stay inside the workspace`
- `photo does not use a drive`
- `picture not found; add it again`
- `presets folder must stay inside workspace`
- `question is no longer pending`
- `r_min must be less than r_max`
- `skip_unreadable needs avoid_mm and a read-only measurement from the start`
- `the disc or its calibration batch changed; check and confirm again`
- `the drive did not answer in time`
- `the grating card is a DVD file and does not use a drive`
- `the selected medium is not ready`
- `unknown community ID`
- `unknown job`
- `wait for the running task before changing the disc library`
- `随盘文件只能在运行核心的电脑通过 localhost 使用；手机和局域网无法选择这台电脑的文件夹。`
- `随盘文件目前只支持 DVD±R 单层`

### `editor_ops.py`

- `choose 20, 10 or 5 um cells`
- `colour mapping must be perceptual or vivid`

### `editor_pattern.py`

- `annulus`
- `grid`
- `grid origin`
- `material slots`
- `pattern version must be 1`
- `reference radius`
- `segments`
- `unknown coordinates`
- `unknown pattern`

### `editor_colour.py`

- `colour mapping must be perceptual or vivid`
- `colour materials JSON needs 1–254 texture specs`
- `colour materials file not found: {…}; use --materials JSON or DISCPROBE_COLOUR_MATERIALS`
- `could not load colour print table: {…}: {…}`
- `each colour material needs a hex texture spec`

### `gratingcard.py`

- `A replay needs a DVD work on the 20 µm grid.`
- `An angle leaves the range of the texture response table.`
- `Choose a new output path. A card file already exists.`
- `Choose two or three distinct target angles between −15° and +15°.`
- `Custom lookup and replay inputs need their original channel report.`
- `Give both lens and flash positions to override the table pose.`
- `Give one picture per angle, or supply an archived input with --replay.`
- `Give one title per angle.`
- `Give the path to a DVD geometry JSON or run folder.`
- `Invalid archived grating weight grid.`
- `Invalid role card response table.`
- `Lens and flash coordinates must be finite.`
- `Missing passing channel evidence for texture: {…}`
- `No cells have a table response at all target angles.`
- `No distinct eligible textures passed the channel gate.`
- `Place the pictures inside the disc.`
- `The channel report must index results by texture.`
- `The lens and flash must stay above the tilted disc.`
- `The output path must end in .iso.`
- `The random orientation arrow did not pass the channel gate.`

### `calibrate.py`

- `burning needs --yes-write`
- `cancelled before {…}`
- `cancelled during {…}`
- `the disc is a {…} disc, not {…}`
- `the readable disc length is unknown; cannot apply --avoid-mm`

### `photo.py`

- `Photo L moves the geometry origin outside the supported spiral`
- `Photo L needs a CD or DVD constant-pitch angle map`
- `Use --media dvd with --list-burns or --photos and --burn-record ID.`
- `an existing run directory and cd or dvd media are required`
- `device not found`
- `invalid photo arguments`
- `invalid photo id`
- `invalid photo metadata`
- `invalid run id`
- `invalid {…}`
- `manual L must be finite`
- `manual L requires a CD or DVD angle map`
- `photo directory must stay inside the run`
- `run not found`
- `{…} ({…})`

### `photo_burns.py`

- `Use the geo run folder with its summary.json.`

### `works.py`

- `burn record not found`
- `cannot render design thumbnail`
- `failed work needs a reason`
- `geo run must be relative to the data directory`
- `invalid after-burn choice`
- `invalid archive size`
- `invalid design size`
- `invalid embedded image`
- `invalid thumbnail size`
- `invalid work batch`
- `invalid work filter`
- `invalid work id`
- `invalid work media`
- `invalid work metadata`
- `saved burn preview not available`
- `thumbnail must be a 512 x 512 PNG`
- `unsafe work archive`
- `unsafe work path`

### `works_http.py`

- `application/json required`
- `choice and burn_id required`
- `image/png required`
- `invalid checkburn request`
- `invalid work metadata`
- `one Content-Length required`

### `presets.py`

- `--dis-presets and --replace require --install`
- `BD cannot represent an angle correction`
- `Cannot export geo: {…}`
- `DIS correction base does not match its preset`
- `DIS correction must name a sibling file`
- `DIS correction must stay beside its preset`
- `DIS rejects unknown fields; save as file instead: {…}`
- `DP preset must be an object`
- `DP {…} must be an object`
- `a saved preset already contains its exported corrections; use its geo to refit`
- `cannot identify media; use a catalog or --media`
- `converted DIS preset is missing its correction link`
- `disabled {…} ids must be a text list`
- `geometry exceeds DP numerical range`
- `id __manual__ is reserved by DIS`
- `invertMapping must be a boolean`
- `media must be cd, dvd or bd`
- `output already exists: {…}`
- `output must not overwrite the DP source preset`
- `preset must be an object`
- `{…} must be a list`
- `{…} must be a positive integer <= {…}`
- `{…} must be finite and positive`
- `{…} must be nonblank text`
- `{…} must be null or nonblank text`

### `discfiles_api.py`

- `Invalid files layout request`
- `Invalid outer radius`

### `discfiles.py`

- `DISCPROBE.ID is reserved for disc identity`
- `DVD writable sectors must be 32..{…}`
- `Filesystem metadata does not fit: {…} > {…} sectors`
- `Filesystem metadata overlaps fixed disc identity slots; disable disc identity`
- `ISO path tables support at most 65535 directories`
- `Invalid DVD geometry`
- `Joliet names require at most 64 UCS-2 characters: {…}`
- `Links/junctions are unsupported: {…}`
- `Not a regular file: {…}`
- `Source changed during copy: {…}`
- `Source changed since layout: {…}`
- `Source grew: {…}`
- `Source shortened: {…}`
- `Timestamp outside ISO 9660 range: {…}`
- `files_at must be inner or outer`

### `template.py`

- `ASE 1.0 required`
- `PNG needs an installed CJK font (Microsoft YaHei, Noto Sans CJK or PingFang)`
- `duplicate ASE name`
- `geo fit and setup must be objects`
- `geometry is {…}, requested {…}`
- `geometry must be a JSON object or preset list`
- `invalid RGB ASE block`
- `invalid preset pitch coefficients`
- `media must be dvd, cd or bd`
- `multi-layer presets do not have a single monotonic radius map`
- `only the existing BD CLV geometry is supported`
- `pose needs six finite coordinates and positive camera/light heights`
- `pose prediction is only available for the existing DVD colour model`
- `pose: default or cx,cy,cz,lx,ly,lz in mm (y up)`
- `preset entries must be objects`
- `preset pitch must be positive throughout the disc`
- `preset radii must increase inside the 60 mm disc edge`
- `select one preset with --preset-id (or give a single preset JSON)`
- `size must be an integer in 256..8192`
- `trailing ASE bytes`
- `truncated ASE`
- `unknown geometry media`
- `unsupported ASE block`
- `writable radii must increase between the clamp and outer edge`
- `written annulus is too narrow for the two 0.5 mm safety margins`
- `{…} must be a finite positive number`
- `{…} must be an integer in 1..25000000`

### `template_grid.py`

- `could not read template PNG: {…}`
- `expected a 6000, 12000 or 24000 px square PNG`
- `expected a full-disc PNG up to 256 MiB`
- `grid must be 5, 10 or 20 µm`
- `invalid template batch name`
- `invalid template diffraction scale`
- `invalid template rotation`

### `disexport.py`

- `--along-track-frames is for CD`
- `--along-track-frames must be finite`
- `--along-track-frames {…} moves the geometry origin outside the measured spiral. Check the number: measured CD shifts so far are a few hundred frames.`
- `DiscImageStudio fixes the CD speed at 1200 mm/s ({…} nm per bit), this geo run assumed {…} nm`
- `Use image with the starter preset and its verified check-disc photos.`
- `outside {…}-{…} mm the preset would be {…} deg away from the measured mapping, and a DiscImageStudio preset can't follow it there; {…}. No preset written.`
- `the preset misses the measured map by {…} deg over {…}-{…} mm (outer radius came out {…} mm); check --sectors and the fit range. No preset written.`
- `this geo result measured a disc the drive reads at a constant linear speed, so it holds r0_mm, pitch_um and v_m_s rather than the angular u/v fit this module converts. DiscImageStudio's Blu-ray preset is those three numbers, so use ˋdisexport --geo ... --sectors ...ˋ with no --media, which writes one through discprobe.bdexport`

### `__main__.py · sys.exit`

- `--along-track-frames is for CD`
- `--along-track-frames {…} moves the geometry origin outside the measured spiral. Check the number: measured CD shifts so far are a few hundred frames.`
- `--cd-clv requires --media cd`
- `--completion-sectors is for DVD`
- `--design replaces --picture and --design-npy: give one of them`
- `--dis-presets and --replace only work together with --install`
- `--media {…} does not match {…}, which measured a {…}`
- `--random-below-mm is for DVD for now`
- `--ranges {…}: give LBA ranges as start-end, for example 70000-1900000 or 2000-90000,120000-356000`
- `--resume continues an angular measurement on the disc`
- `--sectors {…}: geo reads 1 sector, on a DVD 16 for one whole ECC block, on a Blu-ray 32 for one recording unit`
- `--skip-mm starts a new CD or DVD angular measurement with automatic ranges`
- `--start-lba is for DVD for now`
- `--start-lba must lie between 32 and the image's end, LBA {…}`
- `--twist-deg is for Blu-ray: a DVD or CD preset carries a pitch profile that is fitted, so its twist is corrected by the angle map rather than by one number`
- `Template export: {…}`
- `a label design (not boolean) needs --textures, one per label`
- `{…} ({…})`
- `{…} Shrink the artwork or re-read this same disc; no new burn is needed.`
- `{…} Shrink the artwork to the measured intervals or re-read this same disc; no new burn is needed.`
- `{…} sectors do not fit on a single-layer Blu-ray ({…}); lower --sectors`
- `随盘文件只支持完整单层 DVD，不支持 CD、BD、追加或随机内圈`

</details>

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
