# 标定页和拍照页走查交付

工作树 `C:/dp-rel/wt/walk-cal-1202`，分支 `codex/walk-cal-1202`，基点 `4ca5347`。

## 提交与改法

- `7512183` 修正标定阶段条、拍照引导和 CD 测量盘估时，补回归并用共用脚本重定位排查索引的引用。
  1. 保存后，CD 以核心返回的预设写入结果为准，DVD 也认核心确认出图会采用的照片 L。已采用显示勾和「已完成」，没照片或出图拒用时仍显示「待拍」。保存页下一步也用这一状态判定。
  2. 等第一张时，有二维码就提示扫码，只有手机链接就提示打开链接，本机模式提示从电脑添加或拖入照片。标定、拍照说明、手机端、检查盘预览和刻录后的提示共用「至少拍 2 张，建议拍 3 张」。核心要求至少两张可用原片、转过角度且读数一致，读数进度继续按核心返回的张数显示。
  3. CD 测量盘估时统一由阶段条显示「约 11 分」。原估时依据是 GH70N、8 倍速，保留在详情。走查里 `359849 sectors` 所在的检测摘要在本卡基点已显示「扇区」，新增中英回归。另把 DVD 照片 L 明细仍显示的 `sectors` 换成中文「扇区」。
- 本报告在单独的提交中记录逐项验收。

## 中英前后截图

以下对照来自同一组 Chrome Headless Shell 测试场景。截图保存在本卡的 C 盘临时目录。

| 场景 | 修前 | 修后 |
| --- | --- | --- |
| DVD 已采用 | [中文](<C:/dp-rel/tmp/walk-cal-1202/before/dvd-adopted-zh.png>) · [英文](<C:/dp-rel/tmp/walk-cal-1202/before/dvd-adopted-en.png>) | [中文](<C:/dp-rel/tmp/walk-cal-1202/after/dvd-adopted-zh.png>) · [英文](<C:/dp-rel/tmp/walk-cal-1202/after/dvd-adopted-en.png>) |
| CD 已采用 | [中文](<C:/dp-rel/tmp/walk-cal-1202/before/cd-adopted-zh.png>) · [英文](<C:/dp-rel/tmp/walk-cal-1202/before/cd-adopted-en.png>) | [中文](<C:/dp-rel/tmp/walk-cal-1202/after/cd-adopted-zh.png>) · [英文](<C:/dp-rel/tmp/walk-cal-1202/after/cd-adopted-en.png>) |
| 本机模式拍照 | [中文](<C:/dp-rel/tmp/walk-cal-1202/before/local-photo-zh.png>) · [英文](<C:/dp-rel/tmp/walk-cal-1202/before/local-photo-en.png>) | [中文](<C:/dp-rel/tmp/walk-cal-1202/after/local-photo-zh.png>) · [英文](<C:/dp-rel/tmp/walk-cal-1202/after/local-photo-en.png>) |
| CD Windows 刻录命令 | [中文](<C:/dp-rel/tmp/walk-cal-1202/before/cd-command-zh.png>) · [英文](<C:/dp-rel/tmp/walk-cal-1202/before/cd-command-en.png>) | [中文](<C:/dp-rel/tmp/walk-cal-1202/after/cd-command-zh.png>) · [英文](<C:/dp-rel/tmp/walk-cal-1202/after/cd-command-en.png>) |
| CD 检测摘要 | [中文](<C:/dp-rel/tmp/walk-cal-1202/before/cd-source-zh.png>) · [英文](<C:/dp-rel/tmp/walk-cal-1202/before/cd-source-en.png>) | [中文](<C:/dp-rel/tmp/walk-cal-1202/after/cd-source-zh.png>) · [英文](<C:/dp-rel/tmp/walk-cal-1202/after/cd-source-en.png>) |

走查原图可对照 [DVD 已采用](<C:/dp-rel/tmp/novice-walk-3/shots/dvd-zh-36-photo-adopted.png>)、[本机拍照](<C:/dp-rel/tmp/novice-walk-2/shots/s3-en-08-photo-page.png>) 和 [CD 检测](<C:/dp-rel/tmp/novice-walk-2/shots/s3-zh-04-source.png>)。

## 测试

浏览器统一用 `tests/browser.mjs` 启动已安装的 Chrome Headless Shell。

- `node --test tests/test_photo_wire_browser.mjs` 在 `4ca5347` 的网页源码上 1 失败，当前 1 通过。中英各验证 DVD、CD 的三种保存状态、二维码和链接分流、本机拍照张数、CD 用时与扇区单位。另从照片页实际点击采用，验证 DVD 的 DIS 预设未写入 L 时也完成阶段条。
- `node tests/test_novice_flow_browser.mjs` 18 项通过。
- `node tests/test_cd_target_browser.mjs` 通过。Disc Lab 测量盘和标靶盘各抽读 96/96 处。
- `node tests/test_walk2_preview_browser.mjs` 通过。覆盖导入批次、实测批次、3 种刻录模式、灯下预览状态和中英文照片标尺。
- `node tests/test_reshoot_browser.mjs` 通过。两组 DVD 重拍都确认成品镜像采用照片 L。另两组在同页和重开页面后采用结果，均保存 2,298,496 扇区。单张试读阶段有 NumPy 运行时警告，四个场景均通过。[重拍结果](<C:/dp-rel/tmp/walk-cal-1202/reshoot/reshoot-evidence.json>) · [同页](<C:/dp-rel/tmp/walk-cal-1202/reshoot/capacity-same-page.log>) · [重开](<C:/dp-rel/tmp/walk-cal-1202/reshoot/capacity-reopen.log>)
- `node --test tests/test_geo_progress.mjs tests/test_geo_unsteady.mjs tests/test_web_guidance.mjs tests/test_photo_wire.mjs tests/test_photocal.mjs tests/test_phone_page.mjs tests/test_start_guide.mjs tests/test_calibration_capacity.mjs tests/test_along_track_stamp.mjs tests/test_rwb_flow.mjs tests/test_ime_activity.mjs` 18 项通过。
- `node --test tests/test_burn_page.cjs` 和 `node --test tests/test_web_errors_browser.mjs` 各 1 项通过。
- `python -X utf8 -B -m pytest -n 2 "--ignore-glob=*b[l]ind*" --basetemp C:/dp-rel/tmp/walk-cal-1202/pytest -p no:cacheprovider tests/test_troubleshoot.py tests/test_web_guidance.py` 8 项通过。
- 额外运行 `node tests/test_web_retry_browser.mjs`。当前分支与基点 `4ca5347` 均在 `noisy` 场景报 `ReferenceError: stopText is not defined`。

## 措辞与验收边界

- 「建议拍 3 张」沿用先前建议的张数，为个别照片读不出或读数分歧留余量。是否采用由核心判断。
- 「约 11 分」是现有刻录估时。真实刻录用时、实物盘面和手机实拍未测。
- 本卡三项走查无待定措辞。

STATUS: DONE
