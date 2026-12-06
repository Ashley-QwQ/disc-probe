# 原生窗口与纸张贴图试点验收

分支 `codex/native-window-1206`，基点按派卡补记取 `03e5704`。Windows 源码入口和便携包均开出了 WebView2 原生窗口。模拟测量跨关窗、重开完成，服务 PID 与任务编号都相同。试点页四组默认截图与基点逐像素一致。Linux、macOS 真机未测。源码 selftest 有一项失败，修复后的定点复核和整次自检的结果分别列在下文。

## 提交

| 提交 | 内容 |
| --- | --- |
| `7d48e3a` | 为新作品纸张增加两种显式选择的贴图，默认样式沿用基点。 |
| `a7ed776` | 增加 `discprobe app`、独立服务生命周期、关窗提示、窗口快照恢复、浏览器回退和 Mac 光驱入口提示。 |
| `507564b` | Windows、Linux 便携入口优先开原生窗口，锁定 Windows 依赖，更新构建核验、单实例测试、中英手册和故障索引。 |
| `fc1f10e` | 打包核验读取 wheel 自身的元数据，解决 setuptools 内含其他包的元数据导致校验拒绝的问题。 |
| `4cc8eed` | 补入随 Python 包分发的 WebView2 SDK 和 proxy-tools 内嵌源码的再分发声明。 |
| `b261ca8` | 重开窗口只恢复作品快照及视图，使预览的“返回”能回到可编辑的作品。 |
| `3e8d558` | 两种语言的快速开始写清关窗、关闭前台服务及停止后台服务的区别，更新故障引用。 |
| `f458922` | 修正 JavaScript 源码截取测试的换行边界，并给嵌套打包测试单独的 pytest 临时目录。 |

## 验收一 · Windows 原生窗口、关窗与重开

在隔离的工作区和用户状态目录下运行 `python -X utf8 -B -m discprobe app --local-only --no-drives --port 0`。实窗报告标题 `disc-probe`、渲染器 `edgechromium` 和有效 HWND。由 pywebview 在页面内点击大厅、新作品、编辑器示例和下一步，再用 WebView2 的 `CoreWebView2.CapturePreviewAsync` 保存内容区。重开回到 `#/preview`，返回到 `#/design` 时“下一步”可用。下列截图均为 2374 × 1570。[大厅](../../tmp/native-window-1206/proof/source-lobby.png) · [编辑器](../../tmp/native-window-1206/proof/source-editor.png) · [出图预览](../../tmp/native-window-1206/proof/source-preview.png) · [重开](../../tmp/native-window-1206/proof/reopen-restored.png) · [重开后返回编辑器](../../tmp/native-window-1206/proof/packed-return-back.png)

| 关窗时的任务 | 重开时及完成后查到的结果 |
| --- | --- |
| 通过已有任务接口运行 `timing --sim cav --seed 5`。夹具只暴露 SIM 光驱，并让子进程等到重开，确保覆盖任务还在运行的时刻。 | 服务 PID `69616`、任务 `j-5c7a335118e0e33c`。关窗前和第二个窗口均查到同一运行中任务，放行后退出码 0，生成测量结果。[关窗](../../tmp/native-window-1206/proof/measure.log) · [重开与结束](../../tmp/native-window-1206/proof/measure-return.log) · [测量输出](../../tmp/native-window-1206/proof/timing-summary.json) |
| 运行 `random` 生成本地镜像，工作期间关闭窗口。 | 服务 PID `60148`、任务 `j-b0526570032055e2`。同一服务返回退出码 0，镜像长 16,777,216 字节。[记录](../../tmp/native-window-1206/proof/task-result.json) |

窗口沿用现有工作区的启动锁、令牌和服务记录。运行中关窗会提示任务继续以及重开命令；终端也提供浏览器地址，可用 `python -m discprobe webui status` 再取。验收夹具自动确认了关窗，确认框外观未用屏幕验证。窗口属性读到 64 × 64 品牌图标，代码设置了独立 AppUserModelID。Windows 任务栏最终显示的图标未用屏幕验证；可双击便携入口，查看任务栏按钮及标题，再关闭窗口重新打开。[窗口属性](../../tmp/native-window-1206/proof/packed.log)

## 验收二 · 原生内核缺失时的回退

`test_missing_webview2_reuses_browser_service` 模拟 pywebview 只提供旧内核 `mshtml`，断言窗口拒绝该内核、终端提示检查 WebView2 Runtime、浏览器入口恰好收到一次原服务的带令牌地址。`test_single_instance.py` 还覆盖启动器与命令行两种启动顺序、同时启动、工作区复用、运行中任务及虚拟光驱冲突。上述测试通过。未卸载本机 WebView2，系统默认浏览器的真实启动未测。[回退测试](tests/test_native_app.py) · [单实例测试](tests/test_single_instance.py)

Windows 窗口进程以当前用户身份运行。访问光驱沿用已有的 `auto` 传输选择，SPTI 拒绝访问后尝试 IMAPI；Windows DVD 写入沿用现有 IMAPI 流程。普通用户实机读盘、刻录均未测。本卡没有接入物理光驱。[手册](docs/MANUAL.md)

## 验收三 · 相关测试、自检与便携包

测试根目录为 `C:/dp-rel/tmp/native-window-1206`。设置 `TEMP`、`TMP`、`MPLCONFIGDIR` 和各次 pytest 的 `--basetemp`；pytest 使用 `--ignore-glob=*b[l]ind*`。临时 pytest 启动插件将仓库选择器内置的三个 worker 调成共用卡要求的两个。浏览器测试通过仓库入口选择 `chrome-headless-shell` 154.0.8037.57，日志未见 Edge 回退警告。

| 命令或复核 | 实际结果 |
| --- | --- |
| `python -X utf8 -B tools/related_tests.py --base 03e5704 --run` | 选中 94 个 pytest 文件、16 个 Node 测试。首轮 pytest 有 1,573 通过、3 失败、2 跳过，另有 197 个子测试通过、7 条警告，耗时 582.17 秒。16 个 Node 全部通过。[完整记录](../../tmp/native-window-1206/related.log) |
| `python -X utf8 -B -m discprobe selftest`，源码单独运行一次 | 1,523 个检查标为 ok，1 个失败，退出码 1。失败为 `test_geo_unsteady::test_page_calibrate_arguments`。修正后未重跑整套源码 selftest。[自检记录](../../tmp/native-window-1206/selftest.log) |
| `python -X utf8 -B "$env:TEMP/retry_related.py" --base 03e5704 --run`，以 `-k` 定点复核 | 4 通过，2.88 秒。覆盖首轮失败的 JavaScript 截取用例、打包用例 `test_disc_lab_export_gate` 的两个参数，以及中英故障引用校验。原失败分别源于行尾注释吞掉测试拼接的 `return`、嵌套 pytest 继承外层 `--basetemp`。[复核记录](../../tmp/native-window-1206/repair-checks.log) |
| 网页卡补扫测试源码，同样通过相关测试运行器执行额外命中 | `grep_related.py --base 03e5704 --run` 补跑 `test_community_feed.py`，19 通过，1.88 秒。`grep_labels.py --base 03e5704 --run` 补跑 `test_cd_target_browser.mjs` 的 Disc Lab 虚拟 CD 流程，通过。 [打包引用补测](../../tmp/native-window-1206/grep-checks.log) · [界面文字补测](../../tmp/native-window-1206/grep-labels.log) |

对 `tests/` 全目录检查了以下引用。相关测试选择器、补测和截图均只在本机运行。

- `calibrate.js`、`newplan.js`、`preview.js`、`flow-navigation.js`、`newplan.css` 命中通过的 `test_web_guidance.py`，以及 16 个通过的 Node 文件：`test_calibration_capacity`、`test_generation_progress_browser`、`test_geo_progress`、`test_geo_unsteady`、`test_ime_activity`、`test_motion_browser`、`test_narrow_en_browser`、`test_novice_flow_browser`、`test_photo_wire`、`test_photo_wire_browser`、`test_review_library_newwork`、`test_rwb_flow`、`test_start_guide`、`test_walk2_preview_browser`、`test_web_errors_browser`、`test_web_retry_browser`。`realCalibrate`、`stopText =` 的匹配涵盖容量和不稳定转速两个测试，后者的源码截取边界已修复。
- `build_winpack` 命中 `test_brand_assets`、`test_community_feed`、`test_focal_packaging`、`test_pack_inputs`、`test_release_packaging`、`test_single_instance` 和 `test_start_linux`。除上表已列出的打包夹具首轮失败外，各命中通过。还核对了 `discprobe.webui`、`discprobe.__main__` 等改动模块的导入。相关文件名和各轮失败项见日志。
- 中文和英文旧文字查了“检测光盘 / Check disc”“下一步：刻录 / Next: burn”。中文“检测光盘”命中 `test_cd_target_browser.mjs`，补测结果见表。启动命令 `webui --open`、`discprobe app` 命中已通过的 `test_single_instance.py`。功能代码沿用原有函数名。已运行仓库指定的故障引用迁移脚本并复核 `test_troubleshoot.py`。

### Windows 打包与离线启动

在 `fc1f10e` 上执行 `python -X utf8 -B tools/build_winpack.py --ref HEAD --label native-1206 --out C:/dp-rel/tmp/native-window-1206/pack --cache C:/dp-rel/tmp/native-window-1206/inputs`。成功完整构建一次。裁剪前后两次包内 selftest 均通过，核对 674 个应用文件及各平台文件。[构建日志](../../tmp/native-window-1206/winpack.log) · [裁剪前](../../tmp/native-window-1206/pack-untrimmed.log) · [裁剪后](../../tmp/native-window-1206/pack-trimmed.log)

| ZIP | 字节 |
| --- | ---: |
| Windows x64 | 127,656,432 |
| Linux x86_64 | 170,670,367 |
| 完整双平台 | 275,230,627 |
| 核心 | 22,928,132 |

Windows 新增 8 个运行依赖，共 180 个文件，解压后 3,641,267 字节。其实际 ZIP 条目占 1,166,797 字节，其中压缩数据 1,123,141 字节。这个增量按新增依赖条目计，未另建基点整包相减。[体积明细](../../tmp/native-window-1206/pack-sizes.json)

原始 ZIP 解压后，实际启动 `Start (Windows).bat --local-only --no-drives --port 0`。日志确认用了包内 Python 和 pywebview，能从大厅进入编辑器和出图预览。其后把修正的返回导航和许可声明同步到解压副本，限制 WebView2 外部域名解析后再启动，确认重开回到预览并可返回编辑器。系统 WebView2 Runtime 和 .NET Framework 已预装，制作包时用本地锁定材料离线安装。未物理断网。表中 ZIP 取自 `fc1f10e`；后续导航、声明、文档和测试提交未另打最终 ZIP。[原包大厅](../../tmp/native-window-1206/proof/packed-lobby.png) · [原包预览](../../tmp/native-window-1206/proof/packed-preview.png) · [解压副本复验日志](../../tmp/native-window-1206/proof/packed-return.log)

### 依赖下载与许可

新增下载均来自 PyPI 官方文件服务，版本、文件名、标签、URL、SHA-256 已入锁。原有便携 Python 和两平台原有科学计算 wheel 使用本机缓存。proxy-tools 上游此版本只有源码包，构建时用锁定的 setuptools 离线生成 wheel。[仓库锁](tools/pack_inputs.lock.json) · [本次下载清单和散列](../../tmp/native-window-1206/pypi-inputs.json)

| 包 | 版本 | 下载字节 | 许可或用途 |
| --- | --- | ---: | --- |
| pywebview | 6.2.1 | 525,463 | BSD-3-Clause |
| pythonnet | 3.2.1 | 222,572 | MIT |
| clr-loader | 0.3.1 | 55,730 | MIT |
| cffi | 2.1.1 | 185,688 | MIT-0 |
| pycparser | 3.12 | 62,600 | BSD-3-Clause |
| proxy-tools | 0.1.0 | 2,978 | MIT，内含 Werkzeug 的 BSD 源码 |
| bottle | 0.13.5 | 104,846 | MIT |
| typing-extensions | 4.16.0 | 45,571 | PSF-2.0 |
| setuptools | 84.2.1 | 876,263 | MIT，仅构建阶段 |

上述 Python 运行依赖适合与 GPL-3.0-or-later 项目一同分发，须保留各自声明。pywebview wheel 带 Microsoft.Web.WebView2 SDK 1.0.3856.49，其 BSD 三条款声明和 proxy-tools 来源声明均已收录。Windows 系统 WebView2 Runtime 由操作系统提供；Linux 侧 PyGObject 由系统提供（LGPL-2.1+），macOS 侧 PyObjC 为 MIT。[随包声明](tools/native_window_licenses.txt) · [WebView2 SDK 上游许可](https://www.nuget.org/packages/Microsoft.Web.WebView2/1.0.3856.49/License) · [pywebview](https://pypi.org/project/pywebview/6.2.1/) · [PyGObject](https://pygobject.gnome.org/) · [PyObjC](https://pypi.org/project/pyobjc-core/) · [GNU 许可证兼容说明](https://www.gnu.org/licenses/license-list.html)

## 验收四 · 平台差异与真机复核步骤

Windows WebView2 的 `navigator.gpu.requestAdapter()` 实际返回可用适配器。在指定的 headless shell 运行 `node C:/dp-rel/tmp/native-window-1206/platform.mjs`，模拟服务器返回 `darwin`、浏览器无 `navigator.gpu`。实际灯光预览走 CPU，首帧宽 384、无错误；测量页给出“Mac 暂不支持接光驱”并禁用下一步，出图预览说明仍可生成镜像。后端对 9 个光驱动作逐项测试，均返回明确的平台提示。[Windows 渲染器记录](../../tmp/native-window-1206/proof/source.log) · [平台复核脚本](../../tmp/native-window-1206/platform.mjs) · [平台接口测试](tests/test_native_app.py)

**Linux WebKitGTK 真机未测。** 在有图形桌面的 Debian / Ubuntu x86_64 上，用同一可写目录复核：

1. 解压 Linux 便携包。为系统 Python 3.11+ 安装 `python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-webkit2-4.1 python3-venv`。
2. 执行 `python3 -m venv --system-site-packages ~/.venvs/disc-probe-window`，再用 `~/.venvs/disc-probe-window/bin/python -m pip install pywebview==6.2.1`。
3. 在解压目录执行 `DISC_PROBE_WINDOW_PYTHON=~/.venvs/disc-probe-window/bin/python bash start-linux.sh --local-only --no-drives`。确认出现原生大厅，打开示例的灯光预览，在无 WebGPU 的机器上确认出现画面并可旋转，无渲染错误；关窗、重开、返回编辑器。
4. 在同一图形会话另选一个未装 pywebview 或 GI 的窗口解释器运行这条命令，核对终端给出缺包提示、浏览器可打开同一工作区。完成后从大厅退出或运行 `./linux/python/bin/python3 -m discprobe webui stop`。[Linux 安装说明](INSTALL-linux.md)

**macOS WKWebView 真机未测。** 在有桌面的 Mac 上复核：

1. 在源码根目录执行 `python3 -m venv .venv`、`source .venv/bin/activate`、`python -m pip install . pywebview==6.2.1`、`python -m discprobe app --local-only`。
2. 打开原生大厅，导入作品或测量结果，进入编辑器和出图预览，生成本地镜像。进入测量及刻录相关入口，检查“Mac 暂不支持接光驱”提示。
3. 打开灯光预览，核对能显示、旋转；在 WKWebView 检查器中记录 `await navigator.gpu?.requestAdapter?.()` 是否有适配器，以及无适配器时的 CPU 出图结果。关窗并用原命令重开，检查预览及返回操作。用 `python -m discprobe webui stop` 结束。[源码运行说明](docs/MANUAL.md)

## 验收五 · 贴图试点与默认像素

只选“新作品”的纸面。显式查询参数 `paper=laid` 为横向帘纹，`paper=woven` 为交织纤维。去掉参数即为默认；带令牌地址在 `#` 前添加 `&paper=laid` 或 `&paper=woven`。大厅描边、材质颜色保持原样。

在着手改前端之前拍摄基点，改后用同一夹具、主题、尺寸和设备缩放重新拍摄，以整幅 RGB 图中任意通道有差异的像素数计。四组各含基点、默认、帘纹、交织，共 16 张 PNG。复核命令为 `node "$env:TEMP/shots.mjs" before`、`node "$env:TEMP/shots.mjs" after`、`python -X utf8 -B "$env:TEMP/compare.py"`。[并排对比页，点击图片可看原尺寸](../../tmp/native-window-1206/comparison/index.html) · [逐图差异数字](../../tmp/native-window-1206/comparison/pixels.json)

| 主题与视口 | 默认相对基点 | 帘纹相对基点 | 交织相对基点 |
| --- | ---: | ---: | ---: |
| 纸色 1440 × 900 | 0 | 170,144 | 213,133 |
| 墨色 1440 × 900 | 0 | 170,058 | 213,110 |
| 纸色 390 × 844 | 0 | 37,529 | 46,716 |
| 墨色 390 × 844 | 0 | 37,565 | 46,756 |

## 临时文件、磁盘与待决定事项

开跑前 C / D 盘空闲 8,405,843,968 / 9,009,250,304 字节；成功打包前 7,993,569,280 / 9,008,529,408；相关测试前 6,293,934,080 / 9,008,517,120；单独 selftest 前 6,024,179,712 / 9,008,496,640。打包和大测试期间监控两盘 3 GiB 停止线，未触发。已清理四个 ZIP、解压运行时、依赖缓存、本地测试镜像和构建中间件。截图、数字和日志保存在本机临时目录。本卡仅在指定分支提交，未推送、未合并，未上传，未接真光驱。

| 待用户决定 | 本卡提供的依据 |
| --- | --- |
| 是否采用 pywebview 作为发行默认入口 | Windows 源码和便携入口有真窗证据，沿用原服务和系统网页内核。Linux 与 Mac 仍需要真机验收。 |
| 普通 Windows 用户的权限策略 | 当前沿用 SPTI → IMAPI；是否另做按需提权，由实际用户的权限和设备测试决定。 |
| 便携包可接受的体积与系统前提 | 新依赖的压缩条目共 1,166,797 字节。当前离线原生窗口以目标机预装 WebView2 Runtime 为前提；是否另发运行时离线安装材料待定。 |
| 纸张外观 | 原纸面、横向帘纹、交织纤维均可在两主题、两宽度下比较，默认仍为原纸面。 |

STATUS: DONE
