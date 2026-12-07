# 灯下预览布景

[打开并排对比页](C:/dp-rel/tmp/lamp-look-1206/index.html)。在同一行看现状、暗台、反光台和 Discratcher，再切换主题、宽度或机位。点击盘面可看原尺寸整页。两个候选都仅由查询参数启用。

## 提交

| 提交 | 改动 |
| --- | --- |
| `ce7dea4` | 在 DVD 设计页和预览页接入两种可选 Canvas 2D 布景。沿用 DP 的作品区、曝光和调度；新增检查禁用状态及像素边界的浏览器回归用例，补上来源声明。 |
| 本报告，提交题名 `Record lamp stage comparisons and verification` | 记录截图、逐像素验证、帧时间、测试结果和待选项。 |

## 一、并排对比

在基点 `03e5704` 拍了 8 张整页现状。纸色与墨色分别拍 1440 × 900 和 390 × 844，两种机位各一张。镜头在 (0, 70, 330) mm。机位一将盘平放，灯在 (−43.66, 89.79, 330) mm。机位二把灯向右移动 65 mm，绕 X 轴倾盘 17°。每次等精帧就绪再拍。同一套条件下，每个候选各有 8 张整页图，另存改后默认图和原始画布 PNG。

| 外观 | 操作入口 | 同一作品上能看到的区别 |
| --- | --- | --- |
| 现状 | 省略 `lampStage` | 空白夹持区、盘孔和盘缘在黑背景上连成一片。彩色光带随灯位移动，平放和倾盘时都可见。 |
| 方案 A · 暗台 | `?lampStage=bench` | 低反差暗底上分出 7.5 mm 半径的孔、透明夹持圈、反射环和外缘。环上的明暗随灯的方位转动。 |
| 方案 B · 反光台 | `?lampStage=studio` | 台面随主题变化，有投影、镜面亮带和跟随镜头及灯位的高光。可绘区之外的空白沟槽按 740 nm DVD 轨距和入射、观察方向计算一阶波长；随盘文件占用的环段用较弱的漏光。 |

使用本机 `python -m discprobe webui --local-only --no-drives` 的页面入口，在地址上加查询参数后进入设计或预览。已有参数时用 `&lampStage=…`。这些开关不写入作品。

Discratcher 的实盘 GIF 里，中心孔能看穿，夹持环反光窄，强光下出现局部眩光。其通用舞台的镜面条带、随主题变化的环境反射和投影能把盘缘从背景分开。DP 现状最明显的差别在中心与轮廓；作品区已有自己的沟槽彩虹、眩光与亮度标定。两个候选在作品区外作画，保留这套亮度关系。B 的环境亮带与普通数据漏光强度属于布景近似，未用实盘标定。

参考区给出上游 `docs/hologram.gif` 的第 24、90、144 帧（从 0 计数），另有直接运行 `src/discRenderer.ts` 的两张主题图。由 Node 去掉 TypeScript 类型，用只读的 `ringMap.ts` 和仅提供主题值的小模块在独立 WebGL2 页面渲染。上游图是另一张盘、另一机位，用来比较材质。研究目录实际 HEAD 为 `c1227b8`；对照笔记所记 `2d9074a`，该渲染器和 GIF 在两版间无差异。

**截图与页面验收。** 临时目录记作 `T = C:/dp-rel/tmp/lamp-look-1206`。从工作树运行 `node T/capture.mjs before cpu`、`before gpu`（基点），再运行 `after cpu`、`after gpu`、`after fallback` 及 `ref reference`。脚本通过 `tests/browser.mjs` 启动固定的 chrome-headless-shell 154.0.8037.57。Pillow 取 GIF 帧，不用屏幕操作工具。用 `python -X utf8 -B T/gallery.py` 生成对比页；`node T/gallery_check.mjs gallery ui` 实际解码每组 19 张图，8 种切换组合均无水平溢出。[页面验收记录](C:/dp-rel/tmp/lamp-look-1206/gallery-ui.json)

## 二、默认外观与作品区的像素

比较精帧的 8 位 RGBA，每通道容差 **0**。先核对同一后端输出整张精帧的 SHA-256，再比较已经画上布景的画布和最后的整页截图。以像素中心逆投影到盘面，纳入半径 24–58 mm 的整个闭区间，包括图层的空白、亮光和两条环边。裁剪布景时留出 1.5 个设备像素抵消边缘抗锯齿；验收掩膜没有扣掉这圈像素。

| 样本 | 默认改前 / 后整页 | 两候选逐一和基点配对的作品区画布像素 | 最大通道差 |
| --- | ---: | ---: | ---: |
| 灯塔图，CPU，双主题 / 双宽度 / 双机位 | 8 对，6,500,640 像素 | 2,041,444 | 0 |
| 同图，硬件 WebGPU，墨色桌面 / 双机位 | 2 对，2,592,000 像素 | 831,930 | 0 |
| 彩色纹理作品，核心预览器，墨色桌面，设计页及预览页 | 2 对，2,592,000 像素 | 679,392 | 0 |

默认整页合计 **12 对，11,684,640 像素，差异 0**。候选的作品区画布合计 **3,552,766 像素，差异 0**。灯塔图另对最终截屏中的可见环带查了 2,873,512 个像素，最大差值 0。每张候选画布的布景区均有实际像素变化。

命令为 `python -X utf8 -B T/verify.py` 和 `python -X utf8 -B T/colour_verify.py`。彩色样本用 `editor_colour.design` 从 24 × 24 RGB 色样生成，编辑器打开同一作品；截图夹具把预览请求交给真正的 `editor_preview.Renderer.render`，取返回的 PNG。两入口分别对照基点（`git show` 只读提供基点页面模块）及默认、A、B。每个入口在不同布景下的核心 PNG 哈希相同。[逐组灯塔图像素数与哈希](C:/dp-rel/tmp/lamp-look-1206/pixels.json) · [彩色作品记录](C:/dp-rel/tmp/lamp-look-1206/colour-pixels.json)

## 三、帧时间与回退

墨色桌面，视口 1440 × 900；先完成两次机位预览，保持工作和覆盖图缓存。7 个新倾角各记快帧和精帧，以下为中位数，单位 ms。“求解”取 worker 自报时间；“显示”从控件输入计到画布接收位图、完成绘图后的下一次 rAF，不含显示器扫描。CPU 快帧 384 × 384，WebGPU 快帧 591 × 591，均为每像素 1 个样本。精帧均为 591 × 591，每像素 4 × 4 采样；精帧显示一列含 160 ms 停手等待。

| 后端 / 外观 | 快帧求解 | 快帧显示 | 精帧求解 | 精帧显示 |
| --- | ---: | ---: | ---: | ---: |
| CPU 基点 | 15.3 | 19.8 | 254.1 | 433.4 |
| CPU 改后默认 | 16.0 | 18.4 | 257.4 | 435.1 |
| CPU 暗台 | 13.3 | 18.1 | 260.3 | 439.7 |
| CPU 反光台 | 12.4 | 20.4 | 253.4 | 441.0 |
| WebGPU 基点 | 12.5 | 16.1 | 12.7 | 193.3 |
| WebGPU 改后默认 | 12.1 | 16.0 | 13.2 | 193.3 |
| WebGPU 暗台 | 11.7 | 15.3 | 14.3 | 186.7 |
| WebGPU 反光台 | 14.3 | 17.6 | 13.5 | 194.4 |

`node T/drag.mjs drag cpu` 和 `node T/drag.mjs drag gpu` 另从实际太阳控件按下，连续移灯 32 次再松手。每组只在松手后出现一张精帧。间隔包含输入派发与 headless 浏览器绘制开销，单次轨迹不构成帧率保证。

| 后端 | 指标 | 基点 | 暗台 | 反光台 |
| --- | --- | ---: | ---: | ---: |
| CPU | 实际快帧数 / 快帧间隔中位数 ms | 32 / 19.9 | 32 / 21.2 | 32 / 24.0 |
| CPU | 松手至精帧 ms | 432 | 419 | 432 |
| WebGPU | 实际快帧数 / 快帧间隔中位数 ms | 32 / 33.3 | 31 / 33.1 | 32 / 33.2 |
| WebGPU | 松手至精帧 ms | 175 | 172 | 175 |

本机 shell 的默认 D3D12 后端创建 device 时报 `dxil.dll` 错误。帧时间表使用 `--use-webgpu-adapter=d3d11`，浏览器报告 NVIDIA / Turing，`isFallbackAdapter=false`，worker 确认 `backend=webgpu`。另一次禁用 GPU 后启用 `lampGpu=1`，两机位均返回 CPU 精帧，页面无异常、未显示预览失败。实机手机与其他 GPU 后端性能未测。[帧时间](C:/dp-rel/tmp/lamp-look-1206/timings.json) · [CPU 拖动](C:/dp-rel/tmp/lamp-look-1206/drag-cpu.json) · [WebGPU 拖动](C:/dp-rel/tmp/lamp-look-1206/drag-gpu.json) · [回退记录](C:/dp-rel/tmp/lamp-look-1206/after-fallback.json)

## 四、相关测试与许可

- `python -X utf8 -B tools/related_tests.py --base 03e5704 --run` 选中 5 个 pytest 文件、26 个 Node 测试。pytest **156 通过、2 失败**。两个失败都是 `test_release_packaging.py::test_disc_lab_export_gate[True/False]`。发布夹具在外层 pytest 临时目录内解包并启动内层 pytest；内层继承外层的绝对 `--basetemp`，该路径是其当前工作目录的祖先，pytest 参数检查退出 4。这两例均未完成打包断言。其余四个 pytest 文件（品牌资源、预设、排障引用、网页引导）均通过。使用 `--ignore-glob=*b[l]ind*` 和 `--maxprocesses=2` 限制外层 worker。未重跑整批。[完整测试日志](C:/dp-rel/tmp/lamp-look-1206/related.log) · [内层退出原因](C:/dp-rel/tmp/lamp-look-1206/nested-package-true.log)
- 26 个 Node 测试全部通过。全目录检索两个改了 import 的模块 `design.js`、`preview.js` 和新模块、符号 `lamp-stage.mjs`、`drawLampStage`、`lampStage`、`artworkRange`、`dataRings`；共 46 处匹配。没有删除、改名函数或更改界面文案。逐文件的匹配位置和通过结果分别在检索日志、测试日志。`editor_speed_browser.mjs` 是独立测速脚本，未运行；这次实测用的是上述灯位拖动夹具。既有 `lampPose` 的定义和签名未改。[检索明细](C:/dp-rel/tmp/lamp-look-1206/web-card-scan.log)
- 匹配并通过的 Node 用例（文件名省略 `tests/test_` 前缀及扩展名）为 `burn_page`、`design_export`、`disc_files_browser`、`editor_bw_browser`、`editor_desk_browser`、`editor_en_browser`、`editor_fit_browser`、`editor_texlib_browser`、`generation_progress_browser`、`geo_progress`、`gui_handshake`、`ime_activity`、`issue54_browser`、`lamp_stage_browser`、`module_retry_browser`、`motion_browser`、`narrow_en_browser`、`newplan_disc_browser`、`preset_geometry`、`review_library_newwork`、`start_guide`、`touch_group_browser`、`walk2_preview_browser`、`web_errors`、`web_errors_browser`、`web_limits_browser`。新增用例覆盖非整数缩放、1.5 倍设备像素、倾盘、偏心裁切和自定义作品半径。
- `python -X utf8 -B -m discprobe selftest` 运行一次，退出 0，日志含 1,522 条 `ok`，末行 `all checks passed`。未出现 Edge 回退警告。[selftest 日志](C:/dp-rel/tmp/lamp-look-1206/selftest.log)
- 改写的 `lamp-stage.mjs` 文件头列有完整署名和适配内容，仓库根 `NOTICE` 记上游版本与文件路径，中英文 README 的许可小节已登记 GPL-3.0-or-later。Discratcher 源目录只读。
- 开始时 C / D 盘分别空余 8,113,508,352 / 8,769,368,064 字节；大测试和含打包夹具的相关测试前均检查，两盘持续高于 3 GB 检查线。TEMP、TMP、MPLCONFIGDIR 和 pytest 基础目录均在本卡临时根下。测试夹具的 98 个归档及 ISO 样本合计 10,744,682 字节，已删，留下体积清单及日志。正式发布包未打包、未测；真盘未测。[夹具体积清单](C:/dp-rel/tmp/lamp-look-1206/package-sizes.json)

## 五、由人决定

1. 保留现状、选暗台，还是选反光台。当前打开正常页面仍显示现状。
2. 若选反光台，是否接受本机 CPU 连续拖动时 24.0 ms 的中位间隔（基点 19.9 ms）；低性能手机未测。
3. 是否允许只补跑两例发布夹具，为内外层 pytest 分配同一临时根下不同的基础目录。当前记录保留两例失败。

STATUS: DONE
