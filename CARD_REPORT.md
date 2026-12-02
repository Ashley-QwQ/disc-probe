# 网页取值和核心对齐

分支 `codex/web-limits-1201`，基点 `616d2e8`。

## 提交

- `8b480ab` 接入网页校验、导入修复、照片批次选择、模板容量提示和沿轨点计数。新增逐项回归测试、核心限制对照和浏览器截图用例。
- 本报告提交记录验收结果和证据位置。

## 改动、测试和截图

表中的测试名来自 `tests/test_web_limits.mjs`。浏览器同时验证了真实控件和请求。截图保存在 `C:/dp-rel/tmp/web-limits-1201/shots/`。

| 编号 | 改法 | 回归测试名 | 截图 |
| --- | --- | --- | --- |
| B04 | 替换或清除选区时回收未命名、未被填充引用的临时蒙版。撤销保留旧快照。最多 256 个，剩余 16 个起显示余量和删除入口。 | `B04 recycles replaced masks, keeps referenced and named masks and retains undo` | [选区余量](C:/dp-rel/tmp/web-limits-1201/shots/b04-selection-limit-zh.png) |
| B05 | 最多 1024 条填充，普通填充、色彩填充、方向箭头和复制图层内容共用余量。剩余 32 条起显示余量，可展开左栏「填充」逐条删除。 | `B05 caps repeated fills and removing one restores a slot` | [填充上限](C:/dp-rel/tmp/web-limits-1201/shots/b05-fill-limit-zh.png) |
| B06 | 点「填充」时检查手机起点和终点。空白或超出 0–150 mm 时聚焦对应输入框，并在框旁显示范围。 | `B06 Apply rejects y1 at 151 and accepts 150`、`B06 Apply rejects y2 at -1 and accepts 0` | [起点超出范围](C:/dp-rel/tmp/web-limits-1201/shots/b06-effect-range-zh.png) |
| B07 | 间距使用核心的 0.00001–50 mm 闭区间。宽度或点径须大于 0，且最多是间距的一半。 | `B07 Apply rejects pitch_mm at 51 and accepts 50` | [间距超出范围](C:/dp-rel/tmp/web-limits-1201/shots/b07-pattern-pitch-zh.png) |
| B08 | 输入框使用任务指定的一圈范围 −360° 至 360°。点「填充」时拒绝越界角度。 | `B08 Apply rejects angle_deg at 361 and accepts 360` | [角度超出范围](C:/dp-rel/tmp/web-limits-1201/shots/b08-pattern-angle-zh.png) |
| B10 | 按 Unicode 码点计数，检查非空、256 字和 C0 控制字符。未输入时沿用已有的推荐名。自动生成副本名时预留后缀的字数。 | `B10 validates new and copy names using Unicode code points and C0 rules`，另有 `test_newplan_disc_browser.mjs` 的新作品表单断言 | [中文](C:/dp-rel/tmp/web-limits-1201/shots/starter-b10-work-name-zh.png)、[英文](C:/dp-rel/tmp/web-limits-1201/shots/starter-b10-work-name-en.png) |
| B12 | 验证网格每边为 1–2400 个整数格、格距为正，以及蒙版能解码成等长的 0/1 数据。坏网格恢复为默认网格，左栏标出受影响的选区，图层和其余可读条目照常打开。 | `B12 rejects bad mask grids and masks and keeps valid selections` | [打开旧作品后的修复区](C:/dp-rel/tmp/web-limits-1201/shots/b12-b13-import-repair-zh.png) |
| B13 | 要求填充引用一个现有图层或选区。缺失、双重引用和无目标的填充会标出原位置。删除问题条目可以撤销。 | `B13 reports missing, double and empty fill targets and remaps valid layers` | [缺失和双重引用](C:/dp-rel/tmp/web-limits-1201/shots/b12-b13-import-repair-zh.png) |
| B14 | 自动读取每次最多 100 张。超出时默认按加入顺序选最新 100 张，保留其余照片供更换，页面显示总数和已选数。浏览器无法预览的已上传照片仍可由核心读取。 | `B14 defaults to the newest 100 photos and uses the explicitly picked subset`，另有 `test_photo_wire_browser.mjs` 的 101 张照片请求断言 | [101 张中选择 100 张](C:/dp-rel/tmp/web-limits-1201/shots/b14-photo-limit-zh.png) |
| B16 | 下载前刷新盘库，按原记录重新取几何路径与扇区数。核心仍拒绝时，显示请求数、几何容量和需更换的批次记录。当前核心只回原因时，从同一几何的 256 px 旧版模板说明中读取容量。 | `B16 refreshes the same batch before requesting its template`、`B16 uses the geometry capacity and names the record that still fails` | [扇区冲突与记录名](C:/dp-rel/tmp/web-limits-1201/shots/b16-template-capacity-zh.png) |
| B17 | 显示已点数和 5–64 范围，第 65 点不写入。撤销只移除最后一个环点，盘心保留。照片外的点有单独提示。 | `B17 the 65th rim click is ignored and undo leaves space for a replacement`，另有 `test_photo_wire_browser.mjs` 的真实点选和撤销断言 | [撤销后 63 / 5–64](C:/dp-rel/tmp/web-limits-1201/shots/b17-rim-clicks-en.png) |

## 验收

命令在本 worktree 执行。浏览器使用 `tests/browser.mjs` 启动本机 `chrome-headless-shell`。临时文件和截图写到任务目录。

```powershell
$slot = 'C:/dp-rel/tmp/web-limits-1201'
$env:TEMP = $env:TMP = $env:TMPDIR = $slot
$env:DP_TEST_BROWSER = 'D:/20261001film/tools/browsers/chrome-headless-shell/win64-154.0.8037.57/chrome-headless-shell-win64/chrome-headless-shell.exe'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:DISCPROBE_EDITOR_TEST_EVIDENCE = "$slot/editor-evidence"
$env:WEB_LIMITS_SHOTS = $env:PHOTO_TEST_SHOTS = $env:NEWPLAN_SHOTS = "$slot/shots"
$env:NEWPLAN_STARTER_ONLY = '1'

node --test --test-concurrency=1 tests/test_web_limits.mjs tests/test_editor.mjs tests/test_editor_materials.mjs tests/test_editor_rig.mjs tests/test_design_export.mjs tests/test_template_download.mjs tests/test_photocal.mjs tests/test_photo_wire.mjs tests/test_pastworks.mjs tests/test_pastworks_works.mjs
node --test --test-concurrency=1 tests/test_web_limits_browser.mjs tests/test_editor_w245_browser.mjs tests/test_pastworks_browser.mjs tests/test_photo_wire_browser.mjs tests/test_newplan_disc_browser.mjs
python -X utf8 -B -m pytest -n 2 -ra -o "cache_dir=$slot/pytest-cache" --basetemp "$slot/pytest-final" "--ignore-glob=*b[l]ind*" tests/test_web_limits.py tests/test_editor_ops.py tests/test_webui.py tests/test_troubleshoot.py
```

- Node 单元测试 24 项通过。五个浏览器套件通过，其中 W245 的 18 项验收通过，新作品跑了中英文和明暗主题共四组。
- Python 144 项通过。网页常量用核心验证器的边界行为对照。模板用真正的核心函数生成 256 px ZIP 并核对容量文字。故障索引引用仍指向原行，引用测试通过。
- B16 浏览器截图使用本地响应夹具。Node 另测当前核心只回容量错误文字时，网页读取同一记录的旧版 ZIP 并显示两个值。
- 开始时 C / D 盘可用 26.71 / 4.82 GiB。最后一组浏览器测试开始时 24.93 / 4.68 GiB，全程无需触发磁盘等待。

## 取舍与未测

- 打开含坏选区或填充的作品时可以查看、编辑图层和重建选区。需要先明确删除标出的坏条目才能保存或继续到预览，避免用恢复后的数据覆盖原件时丢失条目。保留有效条目的原顺序。
- 图案角度范围按任务限定为 ±360°，核心目前容许更大的角度。回归测试同时验证正负一圈边界都在核心可用范围内。
- 如果模板容量探测因几何记录不可读或旧版模板无法生成而失败，页面仍会给出请求数、记录名和换记录的指引；容量在这种情况下不明。
- 未测实体光驱、真机拍照、刻录、擦除和生成 ISO 的完整流程。浏览器照片和沿轨场景用本地夹具。
- 本卡没有需要用户决定的事项。

STATUS: DONE
