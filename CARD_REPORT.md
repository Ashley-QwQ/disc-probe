# Next 阴影、首页标题和模块加载验收

工作树为 `C:/dp-rel/wt/next-shadow-1202`，分支为 `codex/next-shadow-1202`，基点为 `eca28c7`。

## 提交

- `88eea29` 修正共用 Next 阴影，更新无光驱时的标题，为网页模块加一次重试和刷新提示，并更新相关测试、排障引用行号。
- `37c48c7` 让失败后的动画清理始终作用于发起请求的表单。
- `fb1ee51` 让截取首页源码的 pytest 用例按 ES 模块运行。
- 本报告单独记录验收结果。

## W28 与共用页脚

旧阴影来自 `footer.css` 的 `.bar > #next` 和 `.next-confirm .kit-slide-track`，经 `--footer-lift` 取桌面投影 `--glass-desk`。横向偏移为 `-44 × --mm`，大厅默认 `--mm: 2.4px`，实测 **−105.6 px**。大厅页脚的渐变层用途是让底部内容可读。

共用页脚现在把主控件的阴影横向偏移设为 **0 px**。普通 Next 和刻录确认滑块各自用自己的盒子投影，保留各主题的颜色、模糊半径和纵向偏移。禁用只保留边缘效果，隐藏随控件消失。测量核对了 **27 对**控件边界和 **25 对**启用态投影，另两对是编辑页禁用按钮和刻录页禁用滑块。纸色大厅的纵向偏移和模糊半径分别为 **57.6 px** 和 **24 px**。

首页无光驱时的中英文标题如下。

- 中文「可以先做设计，刻录时再接光驱」
- English “Design now, connect a drive when you're ready to burn.”

## 截图

- 改前 `C:/dp-rel/tmp/next-shadow-1202/screenshots/before/`
- 改后 `C:/dp-rel/tmp/next-shadow-1202/screenshots/after/`
- 每组 **27 张 PNG**。大厅、新建、编辑、预览、刻录替身在 1440×900 下各有纸色与夜色、中英两版，共 20 张。另有每页纸色中文的 390×844 截图共 5 张，以及 2 张禁用态。两组目录都有 `measurements.json`。
- 刻录页用前端替身和测试数据开启确认滑块，未触发写入。大厅截图用示例光驱状态，无光驱标题由双语单测核对。

## W30 模块加载

`home/kit/load-module.mjs` 在首次加载失败时用 `_dp_retry` 查询参数请求一次。调用者共用加载结果，包括重试成功后的模块实例。两次失败时抛出 `module_load_failed`，首页经 `kit/errors.mjs` 显示「页面文件没加载出来。刷新一下页面。」和英文对应提示。新建页在失败后恢复表单状态。预览与编辑器、刻后与刻录共享同一模块实例。

- 改动的入口和调用方为 `index.html`、`dev-photo.html`、`flow-navigation.js`、`lobby.js`、`newplan.js`、`design.js`、`preview.js`、`burn.js`、`afterburn.js`、`calibrate.js`、`checkburn.js`、`faxnews.js`、`faxsfx.mjs`、`guide.js`、`pastworks.js`、`pastworks/works.mjs`、`presetio.js`。
- 保留了 worker、开发照片页的本地 Blob 导入和 Node 模拟脚本的原生 `import()`。浏览器直接加载的静态依赖没有单独的缓存绕过。
- 浏览器拦截通过 **4 个场景**。编辑模块与启动声音模块各经历一次请求失败，带新查询参数的第二次请求成功，随后能进入编辑与预览。编辑模块连续两次失败时，中英文刷新提示均可见，关闭提示后仍停留在原表单。

## 搜索和测试

- 在 `tests/` 搜索两句旧标题全文，中英文均为 **0 处**。`test_lobby_state.mjs` 原先只断言有文字，现已断言两句新标题。
- 对上述模块以及 `api.js`、`calchart.js`、`import-data.js`、`keys.js`、`sfx.js`、`terminal.js`、`errors.mjs`、`handshake.mjs`、`mock-works.mjs`、`pattern.mjs`、`removal.mjs`、`save.mjs`、`works.mjs`、`lobby-state.js`、`footer.css` 搜索了 `tests/`。`faxsfx.mjs` 在测试里无直接匹配。完整命中在 `verification/module-grep-all.txt`。
- `test_photo_wire_browser.mjs` 的手工 import 列表已补上加载器。`test_photo_wire.mjs` 给 VM 源码指定原模块 URL。两者和 `test_burn_page.cjs` 继续替换特定的声音与图表模块。`test_web_errors.mjs` 补上新规则的样本。`test_curve_edit_browser.mjs` 改写的是原有的 `curve-edit.js`，`test_geo_progress.mjs` 和 `test_geo_unsteady.mjs` 的截取段均兼容。
- 运行 `relocate_citations.py .` 移动了 10 条引用，随后验收 `tests/test_troubleshoot.py`。
- Chrome 只用 `D:/studio/kit/browsers/` 下的 chrome-headless-shell 154.0.8037.57。日志位于 `C:/dp-rel/tmp/next-shadow-1202/verification/`。逐个运行 Node 测试，pytest 使用 `-n 2`、`--ignore-glob=*b[l]ind*` 和卡片目录下的 `--basetemp`。

- Node 首轮 **50 / 53** 脚本通过。按脚本串行运行 `node --test --test-concurrency=1 --test-timeout=180000 <文件>`。编辑器性能脚本单独运行并通过。下表保留首轮结果，复验日志另存。
- `test_burn_cancel_browser.mjs` 首轮 **32 项断言通过**，随后 Windows 锁住 Chromium 日志，退出码为 1。把浏览器日志放到 profile 外后复跑，**32 项通过，退出码 0**。
- `test_disc_files_browser.mjs` 首轮等待进入编辑页时超时。用相同用例加上诊断记录复跑，**3 项通过**。保留相同的启动等待和断言。`test_faxnews_browser.mjs` 首轮第二个场景停在 `PENDING`，加诊断记录复跑，纸色、夜色和 390 px 三个场景均通过。两次诊断保留首轮断言。
- `test_module_retry_browser.mjs` 在最后一次表单修正后复验，**4 个场景通过**。所有浏览器验收日志中均无退回 Edge 的警告。
- 含 `test_gui_handshake.py`、`test_web_guidance.py`、`test_web_security.py`、`test_webui.py` 和 `test_troubleshoot.py` 的 pytest 首轮 **68 通过、1 失败、64 子测试通过**。失败用例的源码片段包含 `import.meta.url`，已按 ES 模块执行。单独复跑该用例 **1 通过**。
- `python -X utf8 -B -m discprobe selftest` 退出码 **0**，日志含 **1518** 条 `ok` 和结尾 `all checks passed`。它也通过了中文 CLI 帮助检查。
- 截图与浏览器验收使用模拟服务、前端刻录替身或虚拟光驱。首轮刻录取消测试遗留的虚拟实验目录在 `C:/dp-rel/tmp/next-shadow-1202/discprobe-burncancel/browser-jDhKmy/lab`。自动审批以策略拦截拒绝了对该目录的递归清理，已保留失败现场。
- 实现与验证均已在本地分支提交。没有需要用户决定的实现选择。

### Node 脚本逐项结果

| Node 脚本 | 首轮 |
| --- | --- |
| `editor_speed_browser` | 通过，315.1s |
| `test_afterburn_browser` | 通过，40.3s |
| `test_brand_browser` | 通过，11.4s |
| `test_burn_cancel_browser` | 失败，见上文，56.5s |
| `test_burn_page` | 通过，6.2s |
| `test_calchart` | 通过，0.7s |
| `test_calibration_capacity` | 通过，0.8s |
| `test_csp_browser` | 通过，73.2s |
| `test_curve_edit_browser` | 通过，56.6s |
| `test_design_export` | 通过，1.1s |
| `test_disc_files_browser` | 失败，见上文，47.9s |
| `test_disclab_errors` | 通过，1.7s |
| `test_editor_bw_browser` | 通过，21.0s |
| `test_editor_desk_browser` | 通过，23.0s |
| `test_editor_en_browser` | 通过，51.9s |
| `test_editor_fit_browser` | 通过，30.4s |
| `test_editor_texlib_browser` | 通过，37.2s |
| `test_faxnews_browser` | 失败，见上文，17.8s |
| `test_flow_navigation_browser` | 通过，124.8s |
| `test_generation_progress_browser` | 通过，25.7s |
| `test_geo_progress` | 通过，0.9s |
| `test_geo_unsteady` | 通过，0.8s |
| `test_gui_handshake` | 通过，1.0s |
| `test_gui_handshake_browser` | 通过，4.9s |
| `test_ime_activity` | 通过，14.0s |
| `test_kit_browser` | 通过，22.3s |
| `test_lobby_state` | 通过，1.0s |
| `test_module_retry_browser` | 通过，40.7s |
| `test_motion_browser` | 通过，60.0s |
| `test_narrow_en_browser` | 通过，11.1s |
| `test_newplan_disc_browser` | 通过，81.5s |
| `test_novice_flow_browser` | 通过，67.4s |
| `test_pastworks` | 通过，0.5s |
| `test_pastworks_browser` | 通过，19.2s |
| `test_pastworks_works` | 通过，0.7s |
| `test_photo_wire` | 通过，1.0s |
| `test_photo_wire_browser` | 通过，22.7s |
| `test_preset_geometry` | 通过，0.4s |
| `test_presetio` | 通过，0.4s |
| `test_presetio_browser` | 通过，18.6s |
| `test_review_library_newwork` | 通过，20.8s |
| `test_rw_discs_browser` | 通过，129.7s |
| `test_rwb_flow` | 通过，0.4s |
| `test_shelf_nav_browser` | 通过，9.9s |
| `test_start_guide` | 通过，0.3s |
| `test_touch_group_browser` | 通过，16.4s |
| `test_walk2_preview_browser` | 通过，13.6s |
| `test_web_errors` | 通过，0.5s |
| `test_web_errors_browser` | 通过，9.7s |
| `test_web_guidance` | 通过，0.4s |
| `test_web_limits` | 通过，0.6s |
| `test_web_limits_browser` | 通过，7.1s |
| `test_web_retry_browser` | 通过，19.2s |

STATUS: DONE
