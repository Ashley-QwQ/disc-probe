# geo-skip-bands 交付报告

工作树 `D:/disc-probe/.claude/worktrees/geo-skip`，分支 `fix/geo-skip-bands`，基点 `18bad4b`。只在本分支提交。未推送、合并、切换分支、连接光驱或刻录实体盘。冻结的 `discprobe/pcal.py` 和 `evidence/atlas/*.py` 无改动。

## 按提交交付

- `78f9e42` — 盘库和测量结果页增加「跳过这几段重测」与英文按钮。发现盘内窄缺口时主按钮直接发起只读重测，页面解释继续测可能停回同一处，可用的续测入口仍在详情。新增 `calibrate --skip-unreadable --avoid-mm A-B`、`geo --skip-mm A-B` 和 API 1.9 可选能力 `geo-skip-bands`。更新引用行号，增加核心、网页和浏览器测试。
- `937aaea` — 设计页采用核心允许作画的区间，预览检查清单列出跳过段及插值说明。实测区间单独保留供盘库和诊断使用。补测设计范围、盘库和 CD 拍照集成。
- 本报告提交记录复现、验收及未测项。

## 停止原因

- 原网页续测送空 `avoid_mm`。核心也拒绝 `--resume` 与 `--avoid-mm` 同用。已有的自动排除范围来自回读失败点，每侧 2 mm。旧结果详情没有对应的跳过按钮。旧 CLI 的只读 `calibrate --avoid-mm` 会把半径转为 `geo --ranges` 的 LBA 区间。
- 模拟 DVD 上，`geo._random_parts()` 的内容检查把读不到的扇区归为非随机，形成两个内部缺口。`_repair_ranges()` 会保留内容检查划出的范围，补测后仍留缺口，`geo` 保存 `completion_status=coverage_incomplete`。两次 `summary.json` 都没有 `stopped` 字段。`guide.Result.quality()` 对未达到目标的几何返回 `stopped early`，所以网页的 `stopped_early` 也可能来自一次正常结束的部分测量。
- 模拟 CD 的默认采样恰好没有在这两个注入段留下失败测点，原测量和续测都达到 36 级。另把基准放在第一段前 3 个扇区，用 `--ref-lba 109506` 复现过硬停止。基准两次都能稳住，第一个近基准测点 LBA 109513 仍读失败，`_measure_retry()` 返回空后，`geo._measure_ladder()` 抛出 `could not measure LBA 109513 near the reference`，停止于首拟合之前。普通后续级读失败可以记入 `failed_candidates`，有未补齐的缺口时最后也可能是 `coverage_incomplete`。
- Stevo 的 CD 缺少原始测量日志。未能判断他遇到的是上述哪一条路径。两条默认路径保留。本次跳过重测从头检查盘和转速，重新拟合。旧续测的 `refresh_excluded_ranges` 仍会重开旧 `--avoid-mm`，DVD 的新测点仍经过随机内容检查。显式跳过的结果不会进入旧续测，以免无意重开这些段。

## 半径和使用规则

- 网页只从盘内宽度不超过 4.0 mm 的缺口生成排除段。每侧加 0.5 mm，向外取到 0.1 mm，合并相接或重叠的段。合并后单段上限 5.1 mm。名义半径模型与拟合后半径有偏移，边距用于吸收这类偏移。盘内范围 `39.0–39.6`、`49.2–49.6 mm` 会送 `38.5-40.1`、`48.7-50.1`。
- 几何读点以及几何补测都保持排除段。实测点离排除段两端均在 0.05 mm 内，且两侧可分别读到时，才允许跨缺口插值。其他缺口仍触发覆盖检查。原有噪声、圈数、光驱状态和输出质量检查仍须通过。保存的 `summary.json` 包含名义 `fit.skipped_mm`、拟合后 `fit.coverage.skipped_intervals_mm` 和实测区间。网页请求前列名义半径，测量后列拟合半径。
- 中英结果提示供审查。中文「跳过的半径：…。这些区域的图案位置按两侧的测量值插算，可能有偏差。」英文 “Skipped radii: …. Picture positions in these areas are interpolated from the measurements on either side and may be off.” 盘库、测量结果和作品预览使用这套文案。

## 模拟复现和验收

以下命令的输出、转发脚本和测试日志在 `C:/dp-rel/tmp/geo-skip/`。`hook/sitecustomize.py` 仅用于此次验证，在两个物理半径段注入 SCSI `3/11/00`。CD 的 `disc` 检查子进程由同一脚本标为 CD。DVD 可用性测试把模拟抖动设为 12 µs，因为模拟器默认抖动下即使成功跳段也可能因噪声被判为 `too_noisy`。未调低产品质量阈值。

```powershell
$base = 'C:/dp-rel/tmp/geo-skip'
$env:PYTHONPATH = "$base/hook;D:/disc-probe/.claude/worktrees/geo-skip"
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:DP_TEST_BAD_BANDS = '39.0-39.6,49.2-49.6'
python -X utf8 -B -m discprobe calibrate --drive SIM --media dvd --sim cav --out "$base/base-bad-dvd"
$old = (Get-ChildItem -LiteralPath "$base/base-bad-dvd" -Filter 'geo-*' | Select-Object -First 1).FullName
python -X utf8 -B -m discprobe calibrate --drive SIM --media dvd --sim cav --resume $old --out "$base/base-resume-dvd"
python -X utf8 -B -m discprobe geo --media cd --sim cav --ref-lba 109506 --out "$base/bad-ref"
$env:DP_TEST_SIM_MEDIA = 'cd'
python -X utf8 -B -m discprobe calibrate --drive SIM --media cd --sim cav --skip-unreadable --avoid-mm 38.5-40.1 --avoid-mm 48.7-50.1 --sectors 359849 --preset "$base/final-cd.json" --out "$base/final-cd"
$env:DP_TEST_SIM_MEDIA = 'dvd'
$env:DP_TEST_SIM_JITTER_US = '12'
python -X utf8 -B -m discprobe calibrate --drive SIM --media dvd --sim cav --skip-unreadable --avoid-mm 38.5-40.1 --avoid-mm 48.7-50.1 --sectors 2295104 --preset "$base/final-dvd.json" --out "$base/final-dvd"
python -X utf8 -B -m discprobe calibrate --drive SIM --media dvd --sim cav --skip-unreadable --avoid-mm 38.3-40.1 --avoid-mm 48.5-50.1 --sectors 2295104 --preset "$base/skip-from-baseline.json" --out "$base/skip-from-baseline"
python -X utf8 -B "$base/verify-outputs.py"
```

| 测试 | 几何结果 | 半径与预设 |
|---|---|---|
| 基点 DVD 首测、续测 | 各 28 级，`coverage_incomplete`，网页判为 `stopped_early` | 两次均缺 38.866–39.557、49.053–49.525 mm，另有 24.490–24.522 mm 的内圈缺口。 |
| CD 跳过重测 | 38 级，`good`，角度 sigma 0.137° | 拟合后跳过 38.552–40.134、48.650–50.037 mm，DIS 预设 359,849 扇区。 |
| DVD 跳过重测 | 25 级，`good`，角度 sigma 0.150° | 拟合后跳过 38.317–39.910、48.473–49.867 mm，DIS 预设 2,295,104 扇区。 |
| DVD 按基点缺口加边距重测 | 25 级，`good`，角度 sigma 0.150° | 拟合后跳过 38.117–39.910、48.274–49.867 mm，DIS 预设 2,295,104 扇区。 |

在同为 12 µs 抖动且注入同样坏带的条件下，普通首测和普通续测也都保存 `coverage_incomplete`，三个缺口的边界在 0.001 mm 精度上完全相同。见 `matched-normal.log`、`matched-resume.log`。

三次跳过重测均 `target_reached`，各保留 3 段实测区间。`guide.reliable()` 和指定出图范围的 `guide.reliable(range)` 均通过。`results geo --out …` 列出读数与跳过的 2 段。测量结果无待补测缺口，`/api/presets` 的导出处理器可直接从三个 `summary.json` 导出，各返回 10 个 DIS 字段。模拟记录仍按原有规则从 `results --latest` 排除。

DVD 用 `python -X utf8 -B -m discprobe checkdisc --geo $dvd --output "$base/dvd-output/check.iso"` 生成检查盘，抽查 300 个扇区通过。用 `python -X utf8 -B -m discprobe image --geo $dvd --output "$base/dvd-output/work.iso"` 生成 2,187,568 扇区的网格作品，抽样核验通过。`$dvd` 为 `final-dvd` 下的几何结果目录。两个 ISO 已删除，留下 `dvd-check.sha256`、`dvd-work.sha256` 与命令日志。

## 回归

- 默认输出对比用改动前后的 `geo --sim cav --out …`、`calibrate --drive SIM --sim cav --out …`。`compare-default.py` 验证 9 个文件的比较结果逐字节相同，其中 5 个 CSV 直接比较原始字节，4 个 JSON 只规范化运行路径和实测耗时。保留 `default-hashes.log`。这组默认模拟 DVD 的标定质量 verdict 为 `too_noisy`，改动前后相同。
- Python 使用 `python -X utf8 -B -m pytest -n 2 -rs '--ignore-glob=*b[l]ind*' --basetemp C:/dp-rel/tmp/geo-skip/pytest-verified $tests`。`$tests` 为 `tests/` 下路径名匹配 `(geo|calibrat|library|guidance|trouble|checkdisc|presets|handshake|webui)` 的 Python 测试。283 通过，1 跳过。跳过的是 `test_checkdisc.py` 缺少 `calib-simple` 参考文件的检查，包内标靶另有哈希检查。最终区间改动后重跑覆盖、盘库、Web catalogue 和 troubleshoot 共 42 通过。已用任务卡指定的 `relocate_citations.py` 刷新行号，引用验证通过。
- 浏览器测试使用 `tests/browser.mjs` 和 `chrome-headless-shell`。CD 与 DVD 各验证详情入口和主按钮、只读 `calibrate` POST、两段 `avoid_mm`、带容量的预设路径、结果列出跳过段。CD 可进入拍照，DVD 存档后提供刻检查盘入口。截图包括 `library-skip-cd-zh.png`、`library-skip-dvd-en.png`、`result-skip-cd-zh.png` 和 `result-skip-dvd-en.png`。全量 MJS 用 `node --test --test-concurrency=1 $tests`，列入 `tests/test_*.mjs` 共 64 个文件。原始日志 `mjs.log` 共 94 项，92 通过，2 个拍照测试夹具因多行 import 提取失败。修复后复跑两项及设计、盘库导航和跳段浏览器回归，6 通过，0 失败，见 `mjs-fix.log`。全量中的两组 Disc Lab 拍照场景均通过，包含方向箭头预览。
- 开跑时 D 盘余约 7.59 GiB，跑全部 MJS 前仍高于 5 GB。预设和盘库的两个既有浏览器夹具按各自默认值短暂把截图写到了工作树的 `.impeccable/`，已移至 C 盘。全量浏览器测试前后 Windows Security 4625、4740 事件均为 0。

## 未测和审查项

- 真实 CD/DVD、真实光驱、实体刻录和实拍未测。网页在已有 drive ID 时使用原光驱，核心检查盘种和批次。请用户放回原测量盘。同批且无唯一盘号的另一张实体盘无法由这条新入口区分。
- 排除段用于几何读点和补测。开头保留标准只读盘检查与定速检查，后者若本身无法通过，结果仍会报失败。只有几何缺口可定位时才提供跳过，单靠「测量停止」的提示不会猜半径。
- 跳过段实物位置偏差未知。请审查上述中英文案，以及 0.5 mm 边距和 5.1 mm 单段上限是否适合首版。
