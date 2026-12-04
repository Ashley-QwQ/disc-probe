# 光栅组角度预览、串扰提示和观盘图

工作分支为 `codex/grating-preview-1203`，基点为 `6c08cd1`。

## 提交

- `76ba72d` 把光栅预测接到 ISO 的同一套求解权重上，加入 CLI、API 1.14、编辑器角度预览和刻录后观盘图。补齐中英文说明、回归测试及排错引用行号。
- `a0bc756` 保存固定时钟的 ISO 比对脚本、比对结果及中文浅色和深色截图。
- 本提交记录验收结果。

## 交付

- 编辑器光栅组内可打开「角度预览」。拖动倾角时计算最长边至多 80 px 的快帧，停手后计算至多 320 px 的精细帧。画框里并排显示最近角度的目标图和当前角度的模型模拟。每个目标角度显示对比度、每张其他图的串扰和超阈值提醒。
- 纹理模型沿用 `illumination`、纹理响应表、`target_mixes` 和最终保留的材质权重。指标基于亮度图案拟合。串扰达到 25% 或目标对比度低于 15% 时给出模型提醒。相同图案按至少 50% 串扰处理，互补图案的反相响应不计为正向串扰。
- `disc-probe gratingcard --design work.discdesign --preview-angles -6.5 0 3 --preview-out preview` 可独立输出 RGB PNG 和 `metrics.json`，无需几何文件或光驱。
- API 能力名为 `grating-preview`。`POST /api/grating-preview` 按作品版本求解一次，角度请求复用权重，过期请求可被取代或显式取消。网页的光栅组预览和生成共享后端光栅组栅格化。
- 生成完成、重新加载后的生成结果和刻后页，可从对应 ISO 的观看记录取得盘面朝向、眼距、灯位、摇盘轴和角度顺序。画面沿用编辑器的纸色、墨色与铜琥珀强调色。

## 验收

临时文件放在 `C:/dp-rel/tmp/grating-preview-1203/`。开跑前及大测试前检查 C、D 盘空间。浏览器由 `tests/browser.mjs` 以 `D:/studio/kit/browsers/` 下的 chrome-headless-shell 154.0.8037.57 启动。

- **预测和 API。** `tests/test_grating_preview.py` 的 5 项检查覆盖相同帧和互补帧的串扰、低对比度、预测与 ISO 的权重逐项一致、模型 XYZ 响应、CLI 输出、API 1.14 能力声明、错误输入与并发取消。
- **ISO 逐字节比对。** `python -X utf8 -B evidence/grating-preview/iso_parity.py evidence/grating-preview/iso-parity.json`。对同一组三帧作品用默认光栅纹理分别在 `6c08cd1` 和当前代码生成 ISO9660 镜像，时间固定在 2026-12-02 12:00:00 UTC。两个 16,777,216 字节的 ISO 逐字节相同，标签数组也相同。两份 ISO 的 SHA-256 均为 `0488d3cb9ead987d74f059ca151b3aeb94624fb9864322591172fea8b51823b5`。
- **浏览器验收。** `node tests/test_grating_group_browser.mjs` 通过。真实拖动控件出现快帧和精细帧、两张图的指标及串扰提醒。375 px 宽英文界面无横向溢出。虚拟盘的 ISO 在生成中重载后继续完成。观盘图的眼距为 223.56 mm，灯方位为 0°、高度 221.74 mm，按 X 轴从 0° 摇到 +6°。证据为 [浅色截图](evidence/grating-preview/grating-preview-paper-zh.png) 与 [深色截图](evidence/grating-preview/grating-preview-dark-zh.png)，均为中文、1440 × 900。浏览器测试无 Edge 回退。
- **排错引用。** 按共用规矩运行行号迁移脚本，`tests/test_troubleshoot.py` 的 5 项检查通过。
- **自检。** `python -X utf8 -B -m discprobe selftest` 退出码为 0，末尾为 `all checks passed`，包括新增 CLI 参数的中文帮助。
- **全量 pytest。** `python -X utf8 -B -m pytest -q -p xdist -n 3 tests tests/scipy_oracle_checks.py -p no:cacheprovider "--ignore-glob=*b[l]ind*" --basetemp C:/dp-rel/tmp/grating-preview-1203/pytest-final -p card_path_guard -o tmp_path_retention_policy=failed -rs` 退出码为 0，486.11 秒内 1,654 项通过、210 项子检查通过、2 项跳过。`test_checkdisc.py` 缺少可选参考文件，`test_photo.py` 的可选原始照片测试会用受限名称创建临时目录，由临时目录中的 `card_path_guard` 跳过。3 条运行时警告来自 `pcal.py` 的照片测试。首轮通过环境变量加载插件，发布打包测试的子 pytest 继承变量，但其独立模块路径无法加载插件，导致 1 项失败。改为只在父命令用 `-p` 载入后，打包测试的 2 项单独复测和全量终检均通过。

## 网页关联测试

在 `tests/` 搜索了 `design.js`、`design.css`、`preview.js`、`afterburn.js`、`colour-shoot-guide`、`editor-lamp`、`lamp-controls`、`projectText`、`makeGratingFile`、`gratingProblem`、`gratingNote`、`refreshGroupRows`、`groupedRows`、`angleInput`、`colourShootGuide`、`grating-compose`、`grating-preview`、`1.13`，以及原有的「刻录文件已生成」「怎么看、怎么拍」与对应英文。保留原有界面文字。更新了 API 版本断言和光栅组浏览器验收，没有发现需要更新导入替换表的源码截取测试。

- `node tests/` 下以下 10 个脚本通过。`test_burn_page.cjs`、`test_design_export.mjs`、`test_editor_lamp.mjs`、`test_editor_rig.mjs`、`test_geo_progress.mjs`、`test_gui_handshake.mjs`、`test_ime_activity.mjs`、`test_lamp_gpu.mjs`、`test_preset_geometry.mjs`、`test_start_guide.mjs`。
- 除光栅组主验收外，以下 19 个浏览器脚本通过。`test_afterburn_browser.mjs`、`test_csp_browser.mjs`、`test_disc_files_browser.mjs`、`test_editor_bw_browser.mjs`、`test_editor_desk_browser.mjs`、`test_editor_en_browser.mjs`、`test_editor_fit_browser.mjs`、`test_editor_texlib_browser.mjs`、`test_flow_navigation_browser.mjs`、`test_generation_progress_browser.mjs`、`test_lamp_gpu_browser.mjs`、`test_motion_browser.mjs`、`test_narrow_en_browser.mjs`、`test_newplan_disc_browser.mjs`、`test_review_library_newwork.mjs`、`test_touch_group_browser.mjs`、`test_walk2_preview_browser.mjs`、`test_web_errors_browser.mjs`、`test_web_limits_browser.mjs`。
- `node tests/editor_speed_browser.mjs C:/dp-rel/tmp/grating-preview-1203/editor-speed --verify-export` 通过导出投影及 compose/run 交接检查。
- 命中的 `test_grating_design.py`、`test_grating_preview.py`、`test_gui_handshake.py` 和 `test_web_guidance.py` 已纳入全量 pytest。

## 未测与待决定

- 实盘观看效果未测。模型图的范围是作品画框，反映抖动分配前的平均纹理响应。串扰和对比度阈值是界面提醒用的模型估计值。
- 无需另行决定的事项。

STATUS: DONE
