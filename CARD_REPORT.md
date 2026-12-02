# 12 月 1 日 · 网页与核心取值审计

基点 `616d2e8`，分支 `codex/limits-audit-1201`。逐项跟踪了控件和作品导入、预览导出、刻录及刻后检查、标定及续测、电脑和手机拍照、手动沿轨、预设、新作品、往期作品、传真机、社区和网页终端。表内 `home/` 和 `phone/` 相对于 `discprobe/web/`，Python 文件相对于 `discprobe/`。第一组的 B 编号对应本地复现，固定写法和实参均在脚本中。报错原文分开注明 API、CLI 或页面，页面文字按当前源码追踪。

## 按严重程度排序

| 字段 / 操作 | 网页允许的范围 | 服务端和核心限制 | 用户看到的原文 | 严重程度 | 建议怎么改 |
| --- | --- | --- | --- | --- | --- |
| B01 图层宽、高 | 宽度输入和拖动至少 1 mm，无上限。图片高度随宽高比推导，导入也可超 2400 mm（`home/design.js:1172,1193,1308,1998`，`home/design/editor-ui.mjs:122–123`） | `webui.py:1399–1418` 调验证；基点 `editor_ops.py:112,132–135` 上限 2400 mm | 基点英文 `invalid layer transform` 或 `invalid layer height`，中文生成页 `生成失败。` | 挡住用户，已修 | 核心已接受有限正尺寸。导入时在字段旁提示 0、非有限值或比例溢出。 |
| B02 光栅组裁切框宽度 | 按 0.06 mm 单元取整并裁到 2000 列，可送 0.06–120 mm（`home/design.js:2280–2315`） | `webui.py:435–438` 接受 (0,120]，基点 `gratingcard.py:160–171,369–373` 拒绝小于 0.12 或大于 116 mm | `Invalid card dimensions.` / `光栅卡尺寸无效。` | 挡住用户，已修 | 核心已按 1–2000 列放宽，继续按实际图像覆盖和可写环求解。 |
| B03 导入预设的 JSON 包装 | 文件至 2 MiB，整段文本再用 JSON 字符串传输。制表符、换行、反斜线和引号会增加字节数（`home/presetio.js:104–106,469–476,570`） | 基点 `webui.py:2066` 只收 3 MiB；`presets.py:132–142` 允许 2 MiB 的内部 UTF-8 文本 | `invalid request size`，中文页无对应详细说明 | 挡住用户，已修 | 已给 HTTP 包装留出 4 MiB 加 256 KiB，内部文件仍按 2 MiB 判定。 |
| B04 选区数 | 建选区、保存命名选区都追加。重复替换会累积不显示在列表里的临时选区（`home/design/editor-ui.mjs:151,162`，`home/design/editor-controls.mjs:84–88`） | `webui.py:1403`，`editor_ops.py:119–120,270` 最多 256 个，合成会解码每个蒙版 | `at most 256 selections and 1024 assignments` / `生成失败。` | 挡住用户 | 回收未引用的临时选区，保留撤销所需状态。到上限时提示如何删除选区。 |
| B05 填充次数 | “应用填充”每次追加，同一图层可反复点，无普通填充总数提示（`home/design/editor-ui.mjs:164–172`） | `webui.py:1403`，`editor_ops.py:119–120,305–314,376–382` 最多 1024 条 | `at most 256 selections and 1024 assignments` / `生成失败。` | 挡住用户 | 到上限前显示剩余次数，给出移除填充入口。评估能否验证并合并被覆盖的填充。 |
| B06 特效起点、终点 | 标称 0–150 mm，手打 151 或负数仍存进填充，没有查 `validity`（`home/design/editor-controls.mjs:240`，`home/design/editor-ui.mjs:125–136,171–172`） | `webui.py:1403`，`editor_ops.py:171–174` 强制 0–150 | `invalid effect` / `生成失败。` | 挡住用户 | 提交前检查两个数和所选特效，提示哪个值超出 0–150 mm。 |
| B07 图案间距 | 标称 0.001–50 mm。应用时只查 `0 < size <= pitch / 2`，可填 51 mm（`home/design/editor-controls.mjs:239`，`home/design/editor-ui.mjs:125–136,170`） | `webui.py:1403`，`editor_ops.py:169–170`，`editor_pattern.py:16–18` 间距 0.00001–50 mm | `size/pitch out of range` / `生成失败。` | 挡住用户 | 在应用按钮校验界面标称范围，标明间距、线宽及两者关系。 |
| B08 图案角度 | 标称 ±360°，手填仍可传 360001°（同上控件和输入处理） | `editor_ops.py:169–170` 调 `editor_pattern.py:16–17`，角度限于 ±360000° | `angle out of range` / `生成失败。` | 挡住用户 | 应用时将有限角度归到一圈，或拒绝并解释有效范围。 |
| B09 DVD 实验模式导出长纹理表（Windows） | 导入作品可带 128 种各 128 字节纹理，材料总数和单条长度都合规（`home/design.js:2066,2190,2234`，`home/design/export-rules.mjs:115–119`） | `editor_ops.py:111,121–125` 及 `webui.py:288–297,2434–2438` 接受样本，`webui.py:446–453,1238–1243` 展开成长命令行，Windows 拒绝创建子进程 | `job I/O failed` / `任务文件读写失败`，纯英文 API 的中文页面可能只显示 `生成失败。` | 挡住用户 | 通过已有纹理清单文件传给子进程，或增加显式清单参数。报错应能区分进程启动和磁盘 I/O。 |
| B10 新作品名称 | 文本无长度限制，经 `trim()` 后进设计，自动存库先于生成（`home/newplan.js:262–264,1142`，`home/design.js:1924–1943`） | `works_http.py:44–68` 调 `works.py:337–341,418–421`，名称须非空、至多 256 个字符、无 C0 控制字符 | `invalid work name` / `作品名称无效`。保存提示带原因，出图随后用通用失败提示 | 挡住用户 | 新作品与另存副本同步验证，进设计前提示 256 字上限及不可用字符。 |
| B11 BD 预览生成 ISO | 新作品选择 BD 后可编辑；有可选几何时预览可进入生成（`home/newplan.js:64–69,1141–1152`，`home/preview.js:245–254`） | `webui.py:205–206` 在到达 `image` CLI 前拒绝 BD | `this action has no Blu-ray path` / `生成失败。` | 挡住用户 | 预览提前说明该流程支持 DVD、CD，并保留 BD 设计。支持 BD 出图需单独验证。 |
| B12 导入作品的蒙版网格 | 直接复制 `maskGrid` 及选区，导入时未核对宽、高及蒙版数据（`home/design.js:2061–2066`） | `works.py:79–97` 只核作品外层；`webui.py:1403`、`editor_ops.py:151–157` 限每边 1–2400、格距为正、蒙版长度正确且只含 0/1 | `mask grid` 或 `mask bits` / `生成失败。` | 挡住用户 | 在打开时验证蒙版，点出要替换的选区，提供保留图层后重做蒙版的入口。 |
| B13 导入作品的填充引用 | 导入会过滤丢失的图层引用，仍保留丢失的选区引用（`home/design.js:2061–2066`） | `webui.py:1403`、`editor_ops.py:159–168` 要求存在且只引用一种目标 | `unknown assignment target` / `生成失败。` | 挡住用户 | 打开时标出没有对象的填充，让人重新指定选区或删除该填充。 |
| B14 自动读照片的张数 | 电脑和手机可持续加照片，页面将本次所有已上传照片的 ID 发去分析（`home/photocal.js:915–933`，`phone/index.html:453–469`，`home/calibrate.js:2159–2170`） | `webui.py:1128–1132`、`photo.py:968–979` 限 1–100 张，上传和读取分别检查 | `photos must be a nonempty list of photo ids`，中文任务提示可能附同一英文 | 挡住用户 | 明示最多分析 100 张，让用户选本次读的照片。超过时给出当前数量和可操作入口。 |
| B15 手填照片盘号以短横线开头 | 最多 40 字，页面只取 `trim()`，`-7` 可以继续（`home/calibrate.js:1803–1833,2209–2212`） | `webui.py:1128–1132`、`photo.py:993–998` 拒绝以 `-` 开头的 CLI 实参，`photo_burns.py:23–33` 校验盘号本身 | `invalid disc_id` | 挡住用户 | 送 argv 时把参数和值放进同一项，如 `--disc-id=-7`，保留照片盘号约束。页面提示合法范围。 |
| B16 模板扇区数与实际几何容量不同 | 请求直传目录条目的 `sectors`，未再次比对其几何源；旧记录若不同步可送出较大值（`home/design/template-download.mjs:19–30`） | `webui.py:1388–1397`，`template_grid.py:116–130` 调 `template.py:84–90,115–143`，数量不得超过源记录容量，环带还须留两个 0.5 mm 余量 | `Template export: sectors exceed this batch capacity` | 挡住用户，条件为目录值和几何容量不一致 | 服务端按选中的几何源返回冲突两值。网页刷新批次数据，说明如何选正确记录。 |
| B17 手动沿轨点外环 | 5 次点击及一个中心即启用按钮，无点击数上限（`home/photocal.js:592–617`） | `webui.py:2456–2461`，`photo.py:758–777` 只收 5–64 点且坐标在照片内 | 点到第 65 个仍报 `click the outermost ring at least five times` | 挡住用户 | 显示 5–64 点计数，满 64 停止追加并允许撤销最后一点。范围和越界错误用不同提示。 |
| B18 BD 标定向导 | 新作品的无几何批次可进入标定。若已刻 BD 被读取并确认，向导走通用测量分支（`home/newplan.js:535–537,584–604`，`home/calibrate.js:2778–2781,2858–2859`） | `webui.py:209–210` 拒绝 `calibrate + bd`。单独的 `geo --media bd` 仍可测 CLV（`__main__.py:2268–2273,2613` 附近的 geo 帮助和参数） | `this action has no Blu-ray path`，可带通用“检查光盘后重试”前缀 | 挡住用户 | 在下发任务或准备写入前提示 BD 的实测功能和向导支持范围。 |
| DVD 实验材质的导入值 | 普通面板选材时控制 256 槽，导入信任材料列表，可出现重复 ID、未知材料或旧规格（`home/design/editor-ui.mjs:165–186`，`home/design.js:2066`） | `editor_ops.py:111–125,159–170` 需唯一、已定义的槽，规格只支持 RND 或 1–128 对十六进制字符。CLI 还有 `MIX:`，网页 `image` 的 `webui.py:288–297` 不收 | `duplicate material id`、`unknown material`、`material must be a supported hex byte texture`，中文可只见 `生成失败。` | 能绕过，用黑白或重选材质。坏的引用本身要修 | 导入时验证引用和规格，保留合法纹理。翻译并指出哪一项出错。 |
| 颜色与拍摄机位 | 自定义闪光灯位移取整到 10–60 mm，拍摄高度从色板选。旧作品的 `scene`、色彩填充可导入（`home/design/editor-rig.mjs:98–111,125–148`，`home/design.js:2068–2072`） | `editor_ops.py:175–188,289–291` 需 DVD 位图及不同的已知材质。`editor_colour.py:51–79,102–110` 核对机位、距离及活动色表中的纹理 | `colour picture needs a phone and shooting height in scene.rig`、`colour fill needs distinct known material IDs`、`colour texture … is missing from the active colour table; select --table FILE`，中文生成页可只见 `生成失败。` | 能绕过，重选手机和高度、改黑白或更新色板 | 打开时定位受影响图层及旧色板。改为让网页用户能执行的提示。 |
| 普通图片及模板 PNG 的总上传量 | 图片工作副本边长至 4096，最多 16 图层；单张模板 PNG 至 256 MiB。工作体积在导出末段按 JS 字符串长度检查（`home/design.js:278,514–520,582–620,2190–2205`） | `webui.py:89–91,2381–2385` 按实际 UTF-8 字节限 384 MiB；`works.py:20,80–81` 另有 400 MiB 的存库限制 | `这件作品有 … MB，超过一次能交给后端的 384 MB：删掉几个图层或换小一点的图再试。`；若只在服务端越界则 `invalid request size` / `生成失败。` | 能绕过，缩图、减层或压缩模板 PNG | 上传前按 UTF-8 字节计算，显示各层大小。保留限额。 |
| 光栅图全在盘外或可写环外 | 角度已核对 2–3 张、互异且 ±15°，可把图片拖离环带。对完全落在画布外的裁切框也用了图片数量报错（`home/design.js:451–461,2280–2289`） | `gratingcard.py:160–171,215–219,247,289–295` 检查位置、有效覆盖、色表范围及方向箭头；`webui.py:430–438` 只验坐标和宽度 | `光栅组需要 2–3 张图片。`（图片在盘外时也可出现）、`No picture overlaps the writable ring.` / `图片没有落在可写环带内。`、`The measured ring must contain the 12 o’clock arrow at 43.5–52.8 mm.` | 能绕过，移回环带或换覆盖足够的几何 | 在组里标出可写范围、裁切后无内容和箭头占位。 |
| 光栅图片名称以空格再加短横线开头 | 新导入文件名可带前导空格。网页先删开头短横线再 `trim()`（`home/design.js:525,2308`） | `webui.py:411–417` 拒绝清理后以短横线开头的标题 | `invalid titles` / `生成失败。` | 能绕过，改图层名 | 先去首尾空格再清理前导短横线。 |
| 图案跨出实测环且遇内缺口 | 编辑器以最内和最外半径作为文档环带，预览可继续生成（`home/design.js:315–322,2967–2969`，`home/design/editor-ui.mjs:104,122`，`home/preview.js:245–254`） | `__main__.py:1337–1356,1419–1443` 与 `coverage.py:132` 起按实际可用半径校验，未被允许插算的间隙不能写 | `生成失败。`，识别到外推时显示 `design.js:2257–2259` 的中文半径提示 | 能绕过，移图或补测 | 合成和预览使用同一组可写半径区间。标出具体缺口。 |
| CD 音轨几何 | 有测量的 CD 可从目录选批次。选择几何主要按状态和名义环带（`home/design/export-rules.mjs:54–94`） | `__main__.py:495–501,1296–1301` 拒绝 CD-DA 测得的音轨几何用于数据轨图案 | `This geo result measured an audio track burned by DiscImageStudio, which counts positions from a different origin…` / `生成失败。` | 能绕过，读数据盘测几何 | 在目录标明测量轨道类型，生成前给出使用数据盘的下一步。 |
| 随盘文件输入、目录内容与布局 | DVD 页面表单检查容量 32–2295104、余量 0–0.99、步长 0.01；可选网络路径、链接目录、长名称和任意大小文件，后端才读到文件（`home/design/disc-files.mjs:49–54,108–120`） | `webui.py:2462–2468`、`discfiles_api.py:10–41`、`discfiles.py:135–173,189–240` 另要求内圈余量为 0、本机路径、无链接、单文件至 4 GiB−1、Joliet 文件名和总扇区适配 | `files margin must be 0 <= X < 1 (inner placement requires 0)`、`Use a local folder, without links or junctions`、`Invalid Joliet filename: …`、`文件装不下 / files do not fit: …` | 能绕过，排除或改名、换位置、重选目录 | 切到内圈时把余量设为 0。布局报告翻译其他失败并写出文件名、容量差和解决方法。 |
| 随盘文件清单有效期 | 确认后的页面令牌可留到用户下次导出，文件也可能在确认后改变（`home/design/disc-files.mjs:74–77,95–106`，`home/design.js:2178–2182`） | `webui.py:96,145–160,1088–1114` 令牌 15 分钟、单用，绑定源文件摘要 | `confirm the files list before exporting`、`files changed; review and confirm the files list again`；中文生成页可只见 `生成失败。` | 能绕过，回到文件区重查并重新确认 | 令牌失败使确认状态失效，直接引导重新检查清单。 |
| 刻录速度 | 使用驱动返回的列表并允许默认速度（`home/design.js:3087–3093`，`home/burn.js:285–305`） | `webui.py:334–337,934–940` 返回驱动倍速，提交只收 (0,56]。`burner.py:547` 根据记录机选择实际速度 | `invalid write speed (multiples of 1x)`；该措辞也暗示小数无效，实际允许有限小数 | 能绕过，选默认或较低速度。超过 56 来自驱动报告的路径仅静态核对 | 适用条件下过滤不可提交的倍速，提示可选速度。 |
| 刻录路径、换盘和令牌 | 预览结果、恢复出的 ISO 或刻后操作可继续；确认后介质或文件仍可能变动（`home/preview.js:345–406,612–631`，`home/burn-preflight.js:73–93`） | `webui.py:1325–1336,1069–1086,1140–1175` 检查路径、校验记录、30 秒令牌、镜像和盘绑定；`image_output.py:72–93` 检查文件完整性 | `valid burn token required`、`burn token does not match the action, drive, media or ISO`，已有双语的 `镜像缺少当前文件的自检通过记录。请重新生成镜像。` | 能绕过，重新生成或复查再确认 | 对令牌过期明确提示再按住确认。沿用当前安全门及可用的双语验证结果。 |
| 刻录盘号刻印 | 当前刻录页无刻印开关、位置和尺寸控件。照片页手填盘号属于照片来源记录（`home/design.js:3040–3124`，`home/calibrate.js:1810–1833`） | `webui.py:51–74,83–86,222–223` 不放行 CLI 的 `stamp_number`、`disc_number`、位置参数。作品 `disc_code` 是记录字段，见 `webui.py:268–272`、`works.py:585–592`。真实刻印由 `discstamp.py:67–76,240–283` 检查 DVD、1–40 字、字符集和布局 | 网页无入口；直接提交相关参数得到 `argument is not allowed` / `不允许的参数`。CLI 字符不符显示 `The disc number can use only 0–9, A–Z, a hyphen and spaces.` | 能绕过，使用手册中的 CLI 离线预览和单独确认的刻录流程 | 如需正式开放网页刻印，先加预览、共享输入约束及布局校验，把参数绑定到现有刻录确认。 |
| 标定的可写容量 | 手填只校验整数 1–25000000。检测值和目录值也可能进入转换（`home/calibrate.js:1317–1321,1404,2948–2956`） | `webui.py:98–103,352–359` 限 25000000；`calibrate.py:205–213` 的整数参数更宽，最终 `disexport.py:88–96,180–188` 还要求容量与实测半径、拟合相容 | `no preset of … sectors fits … mm; check --sectors and the fit …`、`fit range is outside the full capacity; check the range and sectors. No preset written.` | 能绕过，用实测空白容量 | 提示填同批空白盘的总扇区数，页面列出来源及不相容的拟合范围。 |
| 跳过半径带后没有可测区域 | 续测的排除带由失败区间计算，每段约至 5.1 mm；刻后失败另按半径 ±2 mm 合并（`home/guidance.mjs:11–25,173–184`，`home/calibrate.js:2843–2859`） | `webui.py:232–234,273–286` 验证参数组合与带格式；`calibrate.py:41–86` 还按实际 LBA 块对齐，要求至少有超过 64 扇区的余段 | `--avoid-mm leaves no readable geo ranges longer than 64 sectors` 或 `invalid avoid_mm` | 能绕过，改用普通续测或重测 | 译为“跳过这些半径后没有足够长的区域可测”，说明保留的范围和可用操作。 |
| 电脑照片上传类型和尺寸 | 加入接受 `image/*`，成功解码后发送原文件；手机流程会尝试转 JPEG，有单独的类型提示（`home/photocal.js:915–932`，`home/calibrate.js:2148–2154`，`phone/index.html:375–427,453–460`） | `webui.py:2354–2373` 只收 JPEG、PNG、HEIC、WebP，体积至 72000000 字节，后者来自设计上传上限 | 电脑把 API 原因丢弃，保留 `Unsupported Media Type` 或 `Request Entity Too Large`；重复上传已有 `这张照片已经加过了。转一下盘，拍一张新的。` | 能绕过，换格式或缩图 | 电脑使用响应 JSON 并按格式、超限、链接失效给出对应处理，和手机共享提示。 |
| 手工环线拖动 | 工具按 24–58 mm 夹取单个环，可能重叠。正式标定使用目标默认环（`home/photocal.js:33–35,951–953,970`，`home/calibrate.js:2296–2306`） | `photo.py:63–69,988–991` 的显式 `rings_mm` 要求 2–20 项、25.5–58 mm、严格间距大于 2 mm。正式向导的拖动值未进入这个参数 | 正式页面不会显示 `rings_mm must be increasing radii in 25.5..58 mm, more than 2 mm apart`。视觉上拖动后仍可能保存自动读数 | 能绕过，使用手动沿轨或自动环定位 | 阐明环线拖动的作用。若重新开放自定半径读数，统一夹取与排序。 |
| 手动沿轨可信度与过期对齐 | 滑条使用接口返回的 `limit_mm`，角度为 0–360°。导引页可试多次候选，也可保持页面到原数据改变（`home/photocal.js:272–280,608–648,759–808`） | `webui.py:2456–2461`、`photo.py:739–752,785–794` 绑定登记令牌，拒绝未锁环或不可信读数；`photo.py:326–340` 绑定原测量摘要 | `the registration changed; reopen manual alignment`、`this reading cannot be used: read a candidate that comes out 'ok' with the rings locked`，或仅显示页面的保存失败文案 | 能绕过，重新打开、登记或选候选 | 翻译并将重新对齐按钮和所需条件与消息一起显示。 |
| 预设手填、外部格式和安装 | 手填 CD/DVD 的半径、系数、扇区数，送核心预检；文件可含 BD、多层、未知字段（`home/presetio.js:510–560,575–578`） | `presetio_api.py:33–69`、`presets.py:31–67,149–166,290–322,333–349` 核对半径、正节距、扇区数、BD 32 对齐、版本 2/3/4、可转换性。陌生字段仅归档，不装 DIS | 已有逐条翻译，典型为 `DIS 不接受这些未知字段，请存成文件：…`；未匹配字段为 `预设参数无效。` | 能绕过，按预检更正或保存文件 | 为数值字段就地显示具体范围，并对仅存档的行持续显示原因。 |
| 往期作品 ZIP 与单文件导入 | 可直接拖入 ZIP / .discdesign，页面未显示压缩包结构和大小上限（`home/pastworks.js:683–687,857–870`） | `works_http.py:70–77`、`works.py:20–22,79–97,524–577` 限 ZIP 1 GiB、至多 1024 个条目且解压总量至 1 GiB，作品设计 400 MiB | `没能导入 …：invalid archive size`、`invalid discdesign document` 或 `unsafe work archive`（是否翻译由后端语言决定） | 能绕过，缩小或重导出 | 在文件选择附近注明对应上限，区分格式、体积、损坏。 |
| 网页终端输入 CLI 参数 | `--key value` 接受文本或数字。可输入 `geo --reps 1001`、`random --sectors 25000001`，也可输入本地 CLI 的其他开关（`home/terminal.js:45–49,169–185`） | `webui.py:42–75,98–103,221–223,352–359` 有白名单和计数、扇区、速度、路径限制，CLI `__main__.py:2589–2618,2665–2697` 有额外研究参数 | `invalid reps`、`invalid sectors`、`argument is not allowed` 及网页终端通用提示 | 能绕过，改值或用本机 CLI | 让帮助显示网页实际范围和可提交的参数。保留服务端白名单。 |
| 色彩输入、模板 PNG 解码失败 | 常规图 24 MiB / 3600 万像素，特定模板尺寸 6000、12000、24000，允许选到坏头或损坏 PNG（`home/design.js:565–625`，`home/design/template-download.mjs:67` 起） | `webui.py:2386–2424`、`colour_input.py:206–214`、`template_grid.py:162–183` 检查 MIME、完整解码、尺寸和 256 MiB 限额 | `could not read template PNG: …`、`expected a 6000, 12000 or 24000 px square PNG`，普通图片可能只提示格式错误 | 只是措辞 | 为尺寸、实际文件过大、PNG 损坏分别提供中文和下一步。 |
| 模板姿势或几何类型 | 送盘面选择、12–80 cm 高度和灯位，旧文件还可能保留自定义姿势（`home/design/lamp-pose.mjs:9–29`，`home/design/template-download.mjs:19–30`） | `webui.py:1366–1397`、`template.py:114–143,150–161` 要求同盘种、单层单调几何、6 个有限坐标且相机和灯高度为正 | `Template export: multi-layer presets do not have a single monotonic radius map`，`Template export: pose needs six finite coordinates and positive camera/light heights` | 只是措辞 | 用中文显示哪个字段有问题，提示选单层批次或重置灯位。 |
| 存盘库计数和名称 | 标定正页库存 0–100000，编辑批次名称 120 字。空字段和无效输入在各入口处理方式不同（`home/calibrate.js:1370,1530,2785,2976`，`home/index.html:855,2054`） | `webui.py:2496–2505`、`webui_catalog.py:352–373` 拒绝空名、超长名、非整数、过期目录 ID 和不合规预设路径 | `invalid name`、`invalid count`、`unknown catalogue entry`，或通用任务失败 | 只是措辞 | 给字段级提示，目录过期时刷新后再保存。 |
| 保存标定和手动曲线错误 | 页面提交有限的人工偏移，保存前检查独立点；保存流程也允许旧记录缺失落盘结果（`home/curve-edit.js:135–157`，`home/calibrate.js:2963–2977`） | `curve_edit.py:101–110,135–160,269–294` 校验证据、4–64 点、独立验证阈值。转换与盘库关联检查见 `webui.py:367–377`、`webui_catalog.py:367–378` | `stale_automatic_result: reopen the editor`、`No preset was saved.`、`The calibration is not in the saved catalogue.`；部分曲线码有中文，英语模式可直接显示内部码 | 只是措辞 | 刷新旧曲线并保留草稿，提示在哪一页重开或补测。 |
| 照片组链接、不同刻录记录与来源 | 页面选择历史刻录、手填来源或重用打开的手机链接（`home/calibrate.js:1748–1833,2032–2077,2100–2109`） | `webui.py:1958–1969,1997–2009` 与 `photo.py:816–839,982–998` 校验会话、运行、刻录记录和来源 | `invalid or expired photo token`、`a photo belongs to another burn`，手机普通失败时可能把英文接在 `电脑没收下这张：` 后面 | 只是措辞 | 用双语结构化错误，提示重新扫当前码、切回原刻录，或重新选照片。 |
| 预设导出、安装和无效目录项 | 导出可切“下载”或“安装到 DIS”，列表来自已存预设（`home/presetio.js:575–594`） | `presetio_api.py:8–29,49–69` 只收工作区 JSON；`presets.py:303–322,339–349` 拒绝缺容量、BD 角修正或 DIS 不接收的字段 | `choose a DP preset`、`Cannot export geo: …`、`BD cannot represent an angle correction`（有些未匹配为通用提示） | 只是措辞 | 区分“本机文件移动了”“需要容量”“该格式装不下角修正”。 |
| 传真机纸张、素材和皮肤包 | 可刷新纸张，抓取纸内图片或皮肤资源（`home/faxnews.js:92–145,575,602`） | `webui.py:2129–2142` 调 `news.py:34,155–166,246–267,324–376`；纸张 1 MiB、素材 4 MiB、8 秒、限定 URL 和类型，页面另校验包结构（`home/faxnews-data.mjs:73–129`） | `HTTP …`、`too large (limit … bytes)`、`not a skin parcel`、`asset unavailable (network and cache)` | 只是措辞 | 页面给出失败资源和大小限制、缓存状态及重试操作，保留 URL 和资源限制。 |
| 社区条目导入与刷新 | 页面只送选定 ID，但刷新和确认之间条目可能已变化。通过社区格式检查的预设仍需通过 DP 转换（`home/community.mjs:35–48,73–96`，`home/faxnews.js:346–348,501`） | `webui.py:2010–2050` 按当前 feed 找 ID；`community.py:28–53,91–102`、`community_feed.py:15–29` 验证数据并交 `presets.py:220–230` | `未导入：unknown community ID`、`未导入：community import refused: …`；拉取异常可见 `社区提示未取到：…` | 只是措辞 | 变动时刷新条目；用预设导入已有的中文解释转换拒绝。 |
| 刻后检查及任务兜底 | 仍可重读、查看检查详情或重新打开作品；未知错误从请求和作业事件透传（`home/checkburn.js:79–96`，`home/burn-preflight.js:86` 起，`home/api.js:11–25`） | `webui.py:1898–1904,2544–2562` 只针对现有翻译字典翻译；`burn_gate.py` 的已知门有中英文，普通 OSError 归为一条 | `没有完成，请重试。` 后接原始原因，`任务没有完成。检查光盘后重试：…` 也用于非盘片问题 | 只是措辞 | 根据错误类别给下一步。对已经有双语刻录门的情况继续使用对应文案。 |

## 已对齐的关口

- 普通图层添加、形状导入和选区复制受 16 层限制，`home/design.js:514,659,1985` 与 `editor_ops.py:111–112` 一致。旧 `addEffect()` 自身可越过 16 层，但正式页面的 `buildRight()` 走 `Editor.right()`，普通效果实际新增的是填充，见 B05–B06。
- 原生模板尺寸、单图 MIME、5 / 10 / 20 µm、色彩导入的文件上限及自定义闪光灯位置有前后端对应限制。姿势与目录的条件性错误列在表中。
- 普通预览的旋转、亮度、灯光滑块只影响渲染。刻录批次、介质容量、擦除、状态校验仍由服务端预检处理。Windows CD 网页会给外部刻录路径，从 `home/design.js:3051–3060` 进入。
- 标定向导读速默认 4x，续测重用原设置，服务端也检查只读重测和半径带的组合。手动滑条与核心共用服务器给出的偏移范围；环线手动拖动和提交沿轨值的入口不同。
- 社区搜索条件在网页按当前介质和盘批次筛选，本地接口另有查询长度限制。未向远端上传数据。

## 复现与验收

复现文件为 `C:/dp-rel/tmp/limits-audit/test_limits_audit.py`。B01–B03 直接读同一本地仓库的基点源文件并与当前实现比较。其余 B 行按编号运行，`-k bNN` 可选单项。B12、B13 在脚本中用带编号的参数用例。B16 用目录值和几何容量不一致的本地请求复现，未在浏览器里制造这份目录状态。

```powershell
$slot = 'C:/dp-rel/tmp/limits-audit'
$env:TEMP = $slot
$env:TMP = $slot
$env:PYTHONPATH = (Get-Location).Path
python -X utf8 -B -m pytest -n 2 -ra --basetemp "$slot/repro" "--ignore-glob=*b[l]ind*" "$slot/test_limits_audit.py"
```

### 核心提交与输出一致性

- `502b8ac` 移除图层宽高的 2400 mm 上限，仍校验有限正值。采样以输出盘面网格为界。基点和当前以 2400 × 2400 mm 变换合成的 96 × 96 标签逐字节相等，SHA-256 为 `c0a4b8440183a8fa67e016e9c818f60044784d290e0abd943de3ccc219770d27`。原有 300 mm 样本、2400 mm 边界、新放宽的宽高与纯 JS 合成比对一致。随提交更新并验证了移位的五个离线故障引用。
- `fd18c94` 接受 1–2000 列对应的 0.06–120 mm 宽度。新增边界样本经过求解、打标签和方向箭头检查，测试在写 ISO 前接收标签。旧有 3 mm、两角度样本的 6000 × 6000 标签及纹理顺序与基点逐字节一致，标签 SHA-256 为 `1c5d57b5d97309210e186e510285b2b9cf4f003db43dae2cdf7652057ed19b7b`。现有三角度样本也通过固定标签哈希断言。ISO 生成代码无需变动，完整镜像读回未测。
- `ee1fb0a` 增加预设 HTTP 包装上限，仍按 2 MiB 验证内部 UTF-8 文本。旧请求的原始 HTTP 正文与基点逐字节相等，SHA-256 为 `c8b714c9edbce35a4b543534f6bf53ca4befbcb3f025ddb73b08ca34e7346ef4`。同一预设加制表符至 2 MiB 后生成 4,194,275 字节的请求，基点返回 413，修正后返回相同的 200 正文。已有导入、导出和 2 MiB+1 拒绝的测试通过。

### 命令与结果

以下命令从本 worktree 运行，沿用前面的 `TEMP`、`TMP`、`PYTHONPATH`，Python 用两个 worker。

```powershell
$env:DISCPROBE_EDITOR_TEST_EVIDENCE = "$slot/editor-evidence"
python -X utf8 -B -m pytest -n 2 -ra --basetemp "$slot/pytest-final" "--ignore-glob=*b[l]ind*" -k 'not virtual_readback' tests/test_editor_ops.py tests/test_design_compose_route.py tests/test_gratingcard.py tests/test_webui_grating.py tests/test_presets.py tests/test_troubleshoot.py "$slot/test_limits_audit.py"
python -X utf8 -B -m pytest -n 2 -raP --basetemp "$slot/repro-final" "--ignore-glob=*b[l]ind*" "$slot/test_limits_audit.py"
node --test --test-concurrency=1 tests/test_editor.mjs tests/test_presetio.mjs tests/test_design_export.mjs tests/test_template_download.mjs tests/test_photocal.mjs tests/test_community.mjs tests/test_calibration_capacity.mjs tests/test_along_track_stamp.mjs tests/test_faxnews_data.mjs
```

- 第一条完整执行的测试中，仓库内的 223 项通过，外置复现有 16 项通过、3 项因复现脚本的 HTTP 夹具写法失败。修正夹具并加入 B18 后第二条命令 20 项通过。第一条命令的 `virtual_readback` 用例未执行，以限制临时文件占用。
- 第三条命令 11 项通过，0 失败。用 `tests/browser.mjs` 和禁用 GPU 的 `chrome-headless-shell` 另外启动了 `node --test --test-concurrency=1 tests/test_editor.mjs tests/test_presetio.mjs tests/test_grating_group_browser.mjs`。光栅浏览器用例已启动镜像生成，日志最后记录 82.1%，未完成浏览器断言。
- 开工时 C / D 盘为 10.76 / 5.86 GiB。浏览器用例写入约 4.02 GB 镜像期间，发现 C / D 盘为 2.17 / 5.34 GiB，停止了浏览器与当时的 Python 测试。确认本卡测试进程退出后，C 盘回到 6.46 GiB，再跑小范围验收。自动命令审查以 `blocked by policy` 拒绝删除本卡的临时 Lab 目录，也拒绝了仅删除镜像的命令。残留为 `C:/dp-rel/tmp/limits-audit/grating-group-7aBALJ/lab/`，本卡复现脚本在其上一级的任务临时目录，清理时可保留复现脚本和 Lab 内的 `.webui-jobs` 日志。最后一次磁盘检查时 C / D 盘为 6.18 / 5.33 GiB。

## 未测和需要决定的地方

- 未连接真实光驱，未刻录或擦除。未验证真实手机拍摄、光盘表面效果、真实 BD 向导走到哪个实物关口或远端社区刷新。B09、B14、B17 以服务端小样复现，未在页面上准备相同数量的层、照片或点击。
- 需决定 BD 是否在新作品阶段显示为仅供设计，还是做独立的 BD 标定和出图流程。盘号刻印也需要明确网页是否应开放；若开放，先确定预览和确认如何随每张盘绑定。
- 建议网页会话先处理选区/填充累积、导入错误定位、照片批次上限和 Windows 长纹理清单。坏数据何时允许修复并继续，涉及旧作品导入行为，需由维护者决定。

STATUS: DONE
