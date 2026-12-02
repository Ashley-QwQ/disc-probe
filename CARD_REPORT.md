# 照片读取器 v2（reader-v2-1201）

## 提交

- `2b00f12` 增加进程启动选项 `DISCPROBE_PCAL_READER=v1` 或 `v2`，默认选择 v1。正式 v2 只把 `SUBSAMPLE_SIGN` 改为 −1。起步预设、照片读数和网页的套用判定都认可两个正式版本及各自的指纹。启用 `DISCPROBE_PCAL_CANDIDATE=1` 会得到所选版本的 `-candidate` 读数。候选、未知版本和指纹不符继续返回 `unknown_reader`。手动引导保存记录实际执行读数的版本。附中英文手册、回归测试和故障排查引用行号修正。

每次分析用一个读取器重读整批照片。已存照片没有单张版本或指纹时，沿用批次的标记。任何单张显式标记与批次不一致时，套用返回现有的 `unknown_reader`，先用一个版本重读整批再判断一致性。

指纹沿用冻结源码原始字节的 SHA-256。对 `pcal_frozen_d6375fae.py` 的唯一一处 `+ float(frac_shift[idx].mean())` 替换成 `- float(frac_shift[idx].mean())`，即可复算 v2 的指纹。两版的值已独立复算。

| 读取器 | SHA-256 |
|---|---|
| v1 | `d6375faed8fe489e01854dc09afcbaf057d7042968c5157f5ae56dc8ed4a9f6f` |
| v2 | `7a097162b8d7cfa94bb05ea4c4deba9529abf1fc5f4679260f62f48fb33a6db5` |

按 `docs/API_VERSIONING.md`，核心发布版本和 GUI API 版本继续使用项目原有版本。读取器由进程环境选择，网页通过已有的 `reader_version` 字符串显示读数来源，沿用原有字段、单位和套用流程，GUI 无需新能力开关。API 仍为 1.10。

## 字节级验收

- 清除两项读取器环境变量后，与基点 `616d2e8` 逐字节对比，**23/23** 份 JSON 相同。包括两组实拍的 **17/17** 份原始 `read_photo` 结果、两份整批照片记录、两份整批套用结果，以及另取两张一致的 DVD 照片生成的记录和套用结果。
- 两组实拍在默认 v1 下都因 `photos_disagree` 而未套用，整批套用 JSON 均返回 `verdict_not_ok`。成功套用的 provenance 用 DVD 的 `IMG_7909`、`IMG_7911` 验证。原始读数来自本轮实拍，重放这两张得到相同的 +0.168834 mm，provenance SHA-256 均为 `91ca748a6c19a5fe8288d383bdc8786f05622c0389d4d725d09f4e70fa44cef0`。
- 在 v2 进程中，重新套用和重放上述已存 v1 证据均成功，网页判定也返回 v1。v2 的整批 DVD 记录在默认 v1 进程同样能套用及重放，网页判定返回 v2。
- 验收脚本读取原图，使用 PCAL-C 原记录中的环半径和 CD 的 `pcal.design_burn()`。套用验证使用临时目录中的几何摘要和测试盘号。归档的 CD 摘要缺少光驱身份，临时副本补了测试身份和刻录路径。

## 实拍对照

极差和样本标准差只统计 `status=ok`。表内被拒照片的 L 是读取器诊断值。空值记作 —。

| 照片组 | 版本 | 读通 | L 极差（mm） | L 标准差（mm） | L 极差（CD 帧） | L 标准差（CD 帧） |
|---|---|---:|---:|---:|---:|---:|
| PCAL-C DVD | v1 | 6/11 | 0.3350 | 0.1264 | — | — |
| PCAL-C DVD | v2 | 6/11 | 0.1434 | 0.0541 | — | — |
| CD | v1 | 2/6 | 0.1557 | 0.1101 | 0.9534 | 0.6741 |
| CD | v2 | 2/6 | 0.1657 | 0.1172 | 1.0148 | 0.7176 |

DVD 整批在 v1 下有 3/6 张读通照片落在同一个沿轨偏移区间内，套用要求至少 4 张。v2 有 5/6 张一致，套用 +0.127240 mm。两版 CD 的读通照片各有 2 张，最大一致组均为 1 张，整批未套用。

### PCAL-C DVD

| 照片 | v1 status | v1 L（mm） | v1 ring RMS（mm） | v2 status | v2 L（mm） | v2 ring RMS（mm） |
|---|---|---:|---:|---|---:|---:|
| IMG_7909 | `ok` | 0.2114 | 0.1026 | `ok` | 0.1741 | 0.1026 |
| IMG_7910 | `too_few_votes` | — | 0.1658 | `too_few_votes` | — | 0.1658 |
| IMG_7911 | `ok` | 0.1262 | 0.0405 | `ok` | 0.1084 | 0.0405 |
| IMG_7912 | `ok` | 0.3175 | 0.0490 | `ok` | 0.1272 | 0.0490 |
| IMG_7913 | `too_few_votes` | — | 0.1671 | `too_few_votes` | — | 0.1671 |
| IMG_7914 | `ok` | 0.2700 | 0.0364 | `ok` | 0.2518 | 0.0364 |
| IMG_7915 | `too_few_votes` | — | 0.1652 | `too_few_votes` | — | 0.1652 |
| IMG_7916 | `too_few_votes` | — | 0.1658 | `too_few_votes` | — | 0.1658 |
| IMG_7917 | `ok` | -0.0175 | 0.0619 | `ok` | 0.1538 | 0.0619 |
| IMG_7918 | `poor_angle_coverage` | 0.2032 | 0.1016 | `poor_angle_coverage` | 0.2760 | 0.1016 |
| IMG_7919 | `ok` | 0.0718 | 0.0418 | `ok` | 0.1108 | 0.0418 |

### CD

照片用存储 ID 的前八位标识。L 按 `pcal.CD_FRAME_MM` 换算为 CD 帧。

| 照片 | v1 status | v1 L（帧） | v1 ring RMS（mm） | v2 status | v2 L（帧） | v2 ring RMS（mm） |
|---|---|---:|---:|---|---:|---:|
| 5b069a20 | `too_few_votes` | — | 0.1619 | `too_few_votes` | — | 0.1619 |
| 605f2ac0 | `no_rim` | — | — | `no_rim` | — | — |
| 6a31c6bf | `poor_radius_coverage` | 203.9501 | 0.1174 | `poor_radius_coverage` | 203.9427 | 0.1174 |
| 8ce39f04 | `ok` | 203.8448 | 0.1282 | `ok` | 204.0396 | 0.1282 |
| cb26b419 | `no_rim` | — | — | `no_rim` | — | — |
| d3f4066d | `ok` | 204.7981 | 0.1133 | `ok` | 205.0543 | 0.1133 |

## 命令和回归结果

- 从本 worktree 运行 `python -X utf8 -B C:/dp-rel/tmp/reader-v2/verify_readers.py <模式>`，模式依次为 `baseline`、`default`、`v2-concurrent`。基线由 `git show 616d2e8:discprobe/<模块>` 提取到临时目录。运行 `python -X utf8 -B C:/dp-rel/tmp/reader-v2/verify_saved_readers.py <模式>`，模式依次为 `baseline`、`default`、`replay-v1-under-v2`。最后用 `python -X utf8 -B C:/dp-rel/tmp/reader-v2/summarize.py` 检查 23 份 JSON 及两版指纹，生成逐张结果和校验值。[对照数据](<C:/dp-rel/tmp/reader-v2/comparison.json>)
- `python -X utf8 -B C:/dp-rel/tmp/reader-v2/run_pytest.py` 运行下列命令，覆盖两个正式版本、两个候选标签、未知版本、指纹互换、混合批次、起步预设、网页套用、旧证据重放和故障排查引用。**276 通过、45 个子测试通过、1 跳过**。已有封存读数和已存证据的重放通过。[Python 日志](<C:/dp-rel/tmp/reader-v2/pytest.log>)

  ```powershell
  python -X utf8 -B -m pytest -n 2 -q -rs "--ignore-glob=*b[l]ind*" --basetemp C:/dp-rel/tmp/reader-v2/pytest -o cache_dir=C:/dp-rel/tmp/reader-v2/pytest-cache tests/test_pcal_candidate.py tests/test_pcal_subsample.py tests/test_pcal_assist.py tests/test_photo.py tests/test_photo_l_image.py tests/test_starter.py tests/test_along_track_grid.py tests/test_along_track_preset.py tests/test_webui.py tests/test_webui_catalog.py tests/test_webui_recovery.py tests/test_troubleshoot.py
  ```

- `node --test --test-concurrency=1 tests/test_photo_wire.mjs tests/test_photo_wire_browser.mjs tests/test_photocal.mjs tests/test_phone_page.mjs tests/test_along_track_stamp.mjs`，**5 通过、0 失败、0 跳过**。浏览器用 `tests/browser.mjs` 启动 chrome-headless-shell，关闭 GPU。[Node 日志](<C:/dp-rel/tmp/reader-v2/node.log>)

## 未测和待决定

- `tests/test_photo.py` 的可选封存原图 CLI 重跑因 JPEG 缺失而跳过。光驱、刻录和擦除未测。12-01 CD 视频使用卡片提供的既有统计，本次实拍表来自指定的两组静态照片。
- 建议发布负责人优先审定只含符号修正的 v2。本次 DVD 极差缩小约 57%，CD 的极差增加约 0.061 帧，且只有两张读通。建议补充独立 CD 姿态的样本后决定切换时间。焦距初猜继续使用候选开关。
- 若决定切换，在 `discprobe/pcal.py` 第 31 行把 `DEFAULT_READER = 'v1'` 改为 `DEFAULT_READER = 'v2'`，并同步更新手册的默认值描述。已合格的 v1 读数可继续套用、重放。想采用 v2 数值时，可以用同一批原照片整批重读，已有原图即可。需要保留旧的起步预设证据时，先保留该次 `photo.json`，因为该路径重放仍核对原记录。

STATUS: DONE
