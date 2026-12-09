# 立体字卡交付报告

工作树 `I:/dp-tmp/wt/holo-text-1206`，分支 `codex/holo-text-1206`，基点 `4b2df323`。只在本分支提交。按本轮约定，从共同基点 `6c73b8c3` 应用 `codex/multiview-1206` 到 `6834b62` 的净变更，保留线性历史。无推送或分支合并。

## 提交

- `cce95baa` 引入 DVD 合成光栅、段字典、串流、独立通道检查、16 视角求解与盘面字段。当前卡报告覆盖旧的根目录报告，源分支根报告仍可从其原提交查看。
- `6d0a2e68` 在 DVD 设计页的 PRO-Experimental 加入立体字。文字、字体、等效深度、视差倍数、限白、渐暗和暗混铺可编辑。画布和后端校验共用固定机位的可用视角模型。图层沿用现有移动、缩放、旋转、锁定和撤销。浏览器用 Canvas 2D 窗口投影生成 16 张目标图。后台复用多视角求解器与现有任务机制，支持进度和取消。右栏并排显示目标和模型预测，可逐角查看或来回播放。生成时复用 `multiview_field`、`synth-image` 和 `discprobe.synth.verify`，经检查的镜像进入作品库和既有预览、刻录页流程。盘面目标包含 12 点随机数据对准箭头。API 1.14 以 `holo-text` 能力声明提供入口。未加依赖或字体。

## 整合时的五处冲突

| 文件 | 处理 |
| --- | --- |
| `discprobe/__main__.py` | 保留现有图片几何与照片 L 解析，加入多视角 CLI 和合成镜像子命令。 |
| `discprobe/burner.py` | 保留刻录前身份复核、UTF-8 子进程输出、盘号贴印与原有 CD 补丁处理，加入串流源、管道写入和串流复读。 |
| `discprobe/data/troubleshoot.json` | 保留当前版说明与引用关键词，按整合后源码重定位变动的行号。 |
| `docs/MANUAL.en.md` | 保留 CD/DVD 照片校准步骤，旁边补上多视角 CLI 说明。 |
| `tools/burn_imapi.ps1` | 保留复写、介质检查与 UTF-8 输出，加入标准输入串流字节数。两个参数经独立可选参数传递，假 COM 测试显式绑定串流参数。 |

## 验收

下列 Python 命令都用 `python -B -X utf8 -m pytest -n 2`，缓存、`--basetemp`、浏览器配置和日志放在 `I:/dp-tmp/holo-text-1206/`。全量 Node 开跑时 D 盘剩约 9.19 GB。

| 验收 | 结果 |
| --- | --- |
| pytest `tests/test_holo_text.py tests/test_multiview.py tests/test_synth_dict.py tests/test_synth_target.py tests/test_synth_layout.py tests/test_synth_verify.py tests/test_synth_stream.py tests/test_burner.py tests/test_works.py tests/test_gui_handshake.py tests/test_webui.py` | 166 通过、69 个子测试通过。日志 `python-final.log`。 |
| pytest `tests/test_holo_text.py tests/test_multiview_parity.py::test_original_multiview_fields`，加 `DP_MULTIVIEW_FIELD_PARITY=1` | 5 通过，包括按原任务机制结束求解和取消任务。T7、T8、T9 各 133,009 个采样点的周期和纹理指纹一致。日志 `python-acceptance.log`。 |
| `node tests/test_holo_text.mjs` | 正面坐标固定，右视角看见右侧面。深度 6→12 mm 时测试侧宽 29.50→57.65 px。 |
| `node tests/test_holo_text_browser.mjs` | chrome-headless-shell。两行短字生成 16 张目标，946 个像素求解，10 条进度事件，亮度上限 0.014700618，相对亮度平均绝对误差 0.575%，低于阈值的视角 0 个。生成及读回 64 扇区小样，独立检查 LBA 0、32 的两个 ECC 块及 6 个光栅帧。确认作品为 `iso_ready`，镜像可从现有恢复接口读回。小样在测试后清理。日志 `browser-acceptance.log`。 |
| `python -B -X utf8 I:/dp-tmp/holo-text-1206/check_dark_mix.py` | 从 D 盘原配方启用 `flat` 暗混铺。64 扇区小样中，59 个扇区读回通过。独立检查 2 个 ECC 块、6 个光栅帧，最大 DSV 12。小样已清理。日志 `dark-mix.log`。 |
| `tests/` 下所有 `test_*.mjs` | 共 85 个脚本通过，含独立执行的立体字浏览器测试。CD 靶盘测试因注销中断，重跑通过。窄屏提示断言首轮波动，启用截图记录后重跑通过。复拍测试前 3 个场景通过，回归启动器到时后单独重跑刷新页面的容量场景通过。汇总 `node-final-results.json`，日志 `node.log`、`node-resumed.log`、`node-cd-rerun.log`、`node-novice-rerun.log`、`node-reshoot-rerun.log`。 |

通道抽样按基准编码器的帧末绝对 DSV ≤ 100 和有效光栅帧判定。本次最大 DSV 12，7–15 cb 幅度检查通过。跨编码策略的整帧和设计槽波形比较均出现差异，API 和镜像布局记录保留这些结果。Windows Security 4625/4740 前后检查新增 0 条，记录见 `security-*.txt`。回归用到的整盘模拟镜像已清理，保留了可取得的哈希和中断现场日志。

截图 `I:/dp-tmp/holo-text-1206/screenshots/holo-text-prediction.png`，1440 × 900，中文夜色主题，目标和预测并排。

## 未测及待人工确认

- 本功能验收使用 64 扇区模拟几何小样。整盘立体字镜像、实体光盘、录制后的光学效果和不同刻录机的通道差异未测。运行本功能未接触实体光驱或刻盘。
- 实际导出需要 DVD 照片标定和已有段字典。暗混铺默认关闭。立体字镜像支持多个立体字图层，当前需隐藏普通图层、清除填充和随盘文件。单层目标画幅原设上限为 300,000 个求解格，生成耗时随字像素数变化。
- 首版界面入口位于右栏编辑内容下方，续卡已调整。入口位置、叠层明暗、措辞和并排预览的观感请人工审查。可用视角的模型阈值为峰值亮度 0.005，低于目标的报告阈值为预测与目标亮度比中位数 0.65。

## 界面修正

- `a912ef20` 将目标和模型预测改为占满右栏内容宽度、保持比例的上下对照。大图覆盖画布区域，和右栏共享视角，支持来回播放、Esc 和点击关闭。右栏顶部仅在 PRO 开启且选中立体字时显示「立体字」标签，选中后自动切过去。新建默认放在 6 点，盘心下方 38.6 mm，正面画幅 25 × 15 mm。后端画幅上限从 300,000 调至 400,000 个求解格，以容纳默认画幅和视差留边。较窄的标定环带可回退到较小尺寸。拖出可用区域时保留原位置并显示提示。
- `f8f78f90` 为默认尺寸的截图验收使用两行简字，保留 25 × 15 mm 画幅并实际求解。
- `cf6e10aa` 将「查看大图」放到预览图上方，默认尺寸下也可直接看到入口。

| 验收 | 结果 |
| --- | --- |
| `node tests/test_holo_text_browser.mjs` | 覆盖 PRO 开关、标签选中切换、默认尺寸、无效拖放、两种大图关闭方式、焦点返回、视角同步、来回播放和 375 px 窄屏。64 扇区小样导出与作品库恢复通过。 |
| `node tests/test_holo_text_browser.mjs --default-preview` | 25 × 15 mm 的「十 / 一」共求解 21,389 个像素。右栏图片各 278 × 153 px，大图框宽 718 px。无头浏览器日志 `browser-fix-photos.log`。 |
| `python -B -X utf8 -m pytest -n 2` 运行 `tests/test_holo_text.py tests/test_multiview.py tests/test_gui_handshake.py` | 17 项通过，20 个子测试通过。日志 `python-fix-final.log`。 |
| `tests/` 下全部 `test_*.mjs` | 85 个脚本通过。逐项日志与 `final-results.json` 在 `I:/dp-tmp/holo-text-1206/fix-node-regression/`。 首轮未通过的 `test_phone_page_browser.mjs`、`test_reread_browser.mjs`、`test_rw_discs_browser.mjs` 单独复跑通过，复跑日志在 `I:/dp-tmp/holo-text-1206/fix-node-retries/`。 |

中文夜色主题截图均为 1440 × 900。

- 选中默认尺寸立体字，顶部选中「立体字」，右栏显示真实求解的预测图。`I:/dp-tmp/holo-text-1206/screenshots/holo-text-prediction.png`
- 画布上方打开目标和模型预测对照。`I:/dp-tmp/holo-text-1206/screenshots/holo-text-expanded.png`

浏览器测试前后 Windows Security 4625/4740 新增 0 条。实体盘仍未测试。

STATUS: DONE
