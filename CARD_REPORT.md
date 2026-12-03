# 光栅图层后端栅格化（grating-backend-1202）

基点为 `staging/1202` 的 `eca28c7`，工作分支为 `codex/grating-backend-1202`。

## 提交

- `7fd7612` 增加后端光栅组渲染、作品文件 CLI 入口、API 能力声明与回归测试。
- `848dd7a` 保存 Chromium 与后端的逐像素比对脚本和结果，以及 alpha.1201 的 ISO 字节比对脚本和结果。证据在 `evidence/grating-backend/`。
- 本提交记录验收结果和待决定事项。

## 接口与命令

- API 1.13 声明 `grating-compose` 能力。`POST /api/grating-compose` 接收与 `/api/compose` 同格式的作品 JSON，使用 `groups[].mode`、`layers[].group` 和 `layers[].angle` 识别光栅组。返回 `pictures`、`angles`、`titles`、`axis`、`width` 和 `centre`。把这些字段连同 `geo`、`output` 交给现有的 `/api/run`，使用 `action: "gratingcard"` 和 `media: "dvd"`。旧的 `/api/grating-picture` 上传方式继续可用。
- `python -X utf8 -B -m discprobe gratingcard --design work.discdesign --output iso/card.iso` 从作品直接生成已校验的 ISO，并沿用光栅卡的预览、标签和观看说明。默认使用作品记录的工作区几何，可以用 `--geo` 指定几何文件或量测目录。
- 光栅组按编辑器从顶层到底层的顺序输出，两张或三张图各占一个角度的帧。图层共用 0.06 mm 网格上的外接矩形，裁到 120 mm 画布，ISO 求解时再应用环带限制。画布可见标记决定编辑器当前显示的帧，组内每一帧都会输出。

## 验收

临时目录为 `C:/dp-rel/tmp/grating-backend-1202`，`TEMP`、`TMP` 和 pytest 的 `--basetemp` 都在此目录。浏览器通过 `tests/browser.mjs` 使用 `D:/studio/kit/browsers/` 内的 chrome-headless-shell 154.0.8037.57。运行前和大测试前检查了 C、D 两盘空间。

- `node tests/test_grating_group_browser.mjs` 通过。覆盖编组、角度、自动归档、生成时重载、完成后进入刻录页与退回编辑器。流程使用 Disc Lab 的虚拟光驱，无 Edge 回退。
- `python -X utf8 -B -m pytest -n 2 --dist=loadfile "--ignore-glob=*b[l]ind*" --basetemp <临时目录>/pytest tests/test_grating_design.py tests/test_gratingcard.py tests/test_webui_grating.py tests/test_editor_ops.py tests/test_gui_handshake.py` 首轮通过 153 项。一项新测试把浮点外接框恰好落在网格边界的结果写成了固定预期，已改用离开边界的测试尺寸，保留原网页的向外取整行为。
- 用同样的 pytest 参数和独立的 `pytest-final` 临时目录复测 `tests/test_grating_design.py tests/test_troubleshoot.py`，12 项通过。覆盖新路由及旧 `/api/run` 参数交接、拒绝无效作品、PNG 生成失败时清理暂存、作品文件 CLI 生成已校验的 ISO，以及排错引用。
- `python -X utf8 -u -B -m discprobe selftest` 终检退出码为 0，输出 `all checks passed`。首轮在补齐 CLI 帮助的中文译文前启动，只有新增帮助的翻译检查失败。补齐后，单项检查和完整复测均通过。
- `node evidence/grating-backend/browser.mjs <临时目录>/pixels-final` 调用原网页的 `makeGratingFile`，截取上传的 PNG 和作业参数。`python -X utf8 -B evidence/grating-backend/compare.py <临时目录>/pixels-final evidence/grating-backend/pixel-comparison.json` 将同一作品提交给新路由，比对解码后的每个 RGBA 像素。六组共 13 张 PNG，尺寸、倾轴、角度、顺序和图名全部相同，宽度及盘心坐标在 `1e-12` mm 内一致。
- `python -X utf8 -B evidence/grating-backend/iso_parity.py <临时目录>/pixels-final/aligned evidence/grating-backend/iso-parity.json` 通过。当前旧 HTTP 路径、alpha.1201 标签 `89cb8e3` 的 CLI、以及相同 alpha 基础附带光栅网页入口的 `616d2e8` 旧 HTTP 路径生成的三个 ISO 完整相同，均为 16,777,216 字节。alpha.1201 标签早于上传路由，使用当前旧上传接口保存的同一对 PNG 和等价 CLI 参数。只在比对进程中固定 ISO9660 时间，直接比较完整文件。SHA-256 为 `a5e91296a4d06808f8b583ba2dd3859b1378dbb5843e3563f9af72e97646e98e`。

### 逐像素结果

每个像素任一 RGBA 通道有变化就记为不同。预乘 RGB 的最大差取 8 位通道值。覆盖差按求解器的 alpha ≥ 128 阈值统计，同组的帧取并集，并限制在默认响应表的可绘制环带内。

| 情形 | 画布尺寸 | 像素总数 | RGBA 不同像素 | 最大预乘 RGB 差 | 环带内组覆盖差 |
| --- | --- | ---: | ---: | ---: | ---: |
| 网格对齐 | 48 × 36 | 3,456 | 0 | 0 | 0 |
| 旋转 | 166 × 182 | 60,424 | 1,345 | 28 | 17 |
| 放大和缩小 | 162 × 122 | 39,528 | 21,062 | 15 | 0 |
| 超出盘面 | 150 × 300 | 90,000 | 22,057 | 35 | 0 |
| 源图透明度与图层不透明度 | 172 × 104 | 35,776 | 24,862 | 16 | 27 |
| 三层位置重叠 | 192 × 143 | 82,368 | 7,755 | 33 | 46 |

总计 311,552 个像素，其中 77,081 个有 RGBA 差异，环带内组覆盖并集有 90 个像素跨过阈值。缩放差主要来自 Canvas 2D 与后端双线性插值的权重精度和取整。旋转边缘的覆盖率由后端在边界像素做 8 × 8 子采样，与 Canvas 的覆盖算法有差异。两边的预乘与去预乘取整也有差异，低 alpha 像素的直通 RGB 差异可达到 255。三层重叠的组仍是三个角度的独立帧。

## 未测与待决定

- 未测实盘刻录与光照观感。网页切换新路由由后续网页卡负责。
- 切换网页入口前要决定是否接受表中的采样差异。若新接口也需要与某版 Chromium 对所有输入逐像素一致，需要再定采样和抗锯齿的兼容目标，尤其是透明边缘跨过 alpha 阈值的情况。

STATUS: DONE
