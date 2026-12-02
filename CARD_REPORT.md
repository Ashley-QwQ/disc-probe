# 小白走查二 · 预览和拍照页

分支 `codex/walk2-preview-1202`，基点 `1828c0e`。

## 提交

- `d7de9b7` 修复预览与拍照页，加入中英文浏览器回归。
  - **#12** 盘库和预览共用 DIS 预设提示。可直接生成成品，想刻检查盘则先用 DP 实测这批盘。盘库底部现有按钮仍对应实测。
  - **#15** 预览读取当前批次测量记录的照片修正状态。核心确认可用时显示「检查完成」和「已采用这批盘的沿轨修正」，保留次要操作「重新生成检查盘」。
  - **#13** 彩色按所选实验纹理显示纹理数。光栅组显示光栅卡与角度数。黑白保留两种纹理与抖动的说明。
  - **#17** 灯下图已经显示，等下一帧时标为「正在细化…」。第一帧还没显示时才说「正在准备设计…」。
  - **#18** 拍照页把实测范围放到刻度下方单独一行，保留两端精度和 mm。
- `f0b834e` 更新导入几何测试对旧文案的断言。
- `4453252` 在盘库的实测按钮上标明「可选」，并验证中英文按钮文字。
- `ddf996f` 用 Starter 批次的测量目录查询已采用状态，并覆盖该路径的中英文回归。

## 前后截图

使用同一套本地浏览器夹具和 1440 × 900 视口。检查完成场景复用照片修正接口的返回结构，灯下状态场景让已有帧留在画面上，再延迟下一帧。图片为测试素材。

| 场景 | 改前 | 改后 |
| --- | --- | --- |
| #12 盘库 | [中文](C:/dp-rel/tmp/walk2-preview-1202/before/12-library-zh.png) · [English](C:/dp-rel/tmp/walk2-preview-1202/before/12-library-en.png) | [中文](C:/dp-rel/tmp/walk2-preview-1202/after/12-library-zh.png) · [English](C:/dp-rel/tmp/walk2-preview-1202/after/12-library-en.png) |
| #12 导入预览 | [中文](C:/dp-rel/tmp/walk2-preview-1202/before/12-imported-zh.png) · [English](C:/dp-rel/tmp/walk2-preview-1202/before/12-imported-en.png) | [中文](C:/dp-rel/tmp/walk2-preview-1202/after/12-imported-zh.png) · [English](C:/dp-rel/tmp/walk2-preview-1202/after/12-imported-en.png) |
| #13 彩色 | [中文](C:/dp-rel/tmp/walk2-preview-1202/before/13-colour-zh.png) · [English](C:/dp-rel/tmp/walk2-preview-1202/before/13-colour-en.png) | [中文](C:/dp-rel/tmp/walk2-preview-1202/after/13-colour-zh.png) · [English](C:/dp-rel/tmp/walk2-preview-1202/after/13-colour-en.png) |
| #13 光栅组 | [中文](C:/dp-rel/tmp/walk2-preview-1202/before/13-grating-zh.png) · [English](C:/dp-rel/tmp/walk2-preview-1202/before/13-grating-en.png) | [中文](C:/dp-rel/tmp/walk2-preview-1202/after/13-grating-zh.png) · [English](C:/dp-rel/tmp/walk2-preview-1202/after/13-grating-en.png) |
| #15 已采用 | [中文](C:/dp-rel/tmp/walk2-preview-1202/before/15-adopted-zh.png) · [English](C:/dp-rel/tmp/walk2-preview-1202/before/15-adopted-en.png) | [中文](C:/dp-rel/tmp/walk2-preview-1202/after/15-adopted-zh.png) · [English](C:/dp-rel/tmp/walk2-preview-1202/after/15-adopted-en.png) |
| #17 灯下状态 | [中文](C:/dp-rel/tmp/walk2-preview-1202/before/17-lamp-zh.png) · [English](C:/dp-rel/tmp/walk2-preview-1202/before/17-lamp-en.png) | [中文](C:/dp-rel/tmp/walk2-preview-1202/after/17-lamp-zh.png) · [English](C:/dp-rel/tmp/walk2-preview-1202/after/17-lamp-en.png) |
| #18 半径刻度 | [中文](C:/dp-rel/tmp/walk2-preview-1202/before/18-radius-zh.png) · [English](C:/dp-rel/tmp/walk2-preview-1202/before/18-radius-en.png) | [中文](C:/dp-rel/tmp/walk2-preview-1202/after/18-radius-zh.png) · [English](C:/dp-rel/tmp/walk2-preview-1202/after/18-radius-en.png) |

## 验收

浏览器使用 `chrome-headless-shell`。测试的临时目录和截图都在 `C:/dp-rel/tmp/walk2-preview-1202/`。

| 命令 | 结果 |
| --- | --- |
| `node tests/test_walk2_preview_browser.mjs` | 基点上 22 条断言失败，修复后通过。中英文各自的半径标签重叠均从 2 处降到 0。 |
| `node tests/test_photo_wire_browser.mjs` | 1 项通过，0 项跳过。 |
| `node tests/test_reshoot_browser.mjs` | 2 个虚拟盘重拍场景通过，每个采用 2 张照片。原页和刷新后各 1 项容量测试通过，均保存 2,298,496 扇区。 [重拍结果](C:/dp-rel/tmp/walk2-preview-1202/reshoot/reshoot-evidence.json) |
| `node tests/test_novice_flow_browser.mjs` | 16 项断言通过。 [断言记录](C:/dp-rel/tmp/walk2-preview-1202/novice-flow/assertions.json) |
| `node tests/test_grating_group_browser.mjs` | 1 个端到端流程通过，涵盖编组、角度、生成刻录文件、进入刻录页和返回。 |
| `node tests/test_review_library_newwork.mjs`、`node tests/test_narrow_en_browser.mjs`、`node tests/test_web_errors_browser.mjs` | 3 个脚本通过，涵盖盘库、3 个英文窄屏页面和中英文错误提示。 |
| `node tests/test_photocal.mjs`、`node tests/test_photo_wire.mjs`、`node tests/test_editor_lamp.mjs`、`node tests/test_design_export.mjs` | 4 个脚本通过。 |
| `node tests/test_preset_geometry.mjs`、`node tests/test_geo_progress.mjs`、`node tests/test_start_guide.mjs`、`node tests/test_web_guidance.mjs` | 4 个脚本通过。 |
| `python -X utf8 -B -m pytest -n 2 -p no:cacheprovider --basetemp=C:/dp-rel/tmp/walk2-preview-1202/pytest "--ignore-glob=*b[l]ind*" tests/test_troubleshoot.py tests/test_web_guidance.py` | 8 项通过。引用行号校验通过，引用文件无需调整。 |

光栅测试开始前，C 和 D 盘分别有 18.17 和 3.87 GiB。重拍容量测试期间 C 盘一度降到 2.29 GiB，清理本卡已用完的镜像缓存后恢复到 10.13 GiB。开始新手流程测试前，C 和 D 盘分别有 10.59 和 3.74 GiB。虚拟盘镜像已清理。

## 措辞与未测范围

- 彩色预览用「可用」表示生成前可选的纹理数。生成结果带实际纹理列表时用「用到」，恢复较早文件而接口未提供该列表时仍显示可用数。「可用」是否改为「候选」是本卡唯一拿不准的措辞。
- 灯下图留在画面上等待下一帧时，用现有的「正在细化…」。
- 实盘刻录和颜色未测。所有需要虚拟盘的任务卡测试均已跑完，无阻塞交付的人为决定。

STATUS: DONE
