# 新手流程修正 · novice-flow-1201

分支 `codex/novice-flow-1201`，基点 `616d2e8`。

## 提交

- `ed3c660` 修正标定的进度和光驱状态、照片状态、批次续接、成品刻录换盘和窄屏确认提示。加入 Disc Lab 回归并校正故障排查引用行号。
- `61758d7` 把标定作业与已保存的作品表单关联，关闭原标签页后可以从新标签页恢复。
- `docs: report novice calibration and burn verification` 汇总验收、截图和待定事项。

## 本卡改动与截图

截图默认是中文 1440×900。刻录换盘和确认另抽查中文、英文及 390×900。档案在本机临时目录中。

| 卡片条目 | 改法与结果 | 修改前 | 修改后 |
| --- | --- | --- | --- |
| 1. 回读和拍照状态 | 测量盘抽样回读后，核心的 `disc` 事件已经给出 `blank:false`、`closed:true`。旧网页只把它写进标定表单，底栏还显示旧缓存的「空白可刻」。收到回读后的状态就更新底栏，作业释放光驱后再做一次只读检测。底栏显示「已刻录」，保存页的「拍照」在照片结果确认前显示「待拍」。 | [测量结果](<C:/dp-rel/tmp/novice-flow-1201/before/05-measured.png>) · [保存页](<C:/dp-rel/tmp/novice-flow-1201/before/06-saved.png>) | [测量结果](<C:/dp-rel/tmp/novice-flow-1201/after/05-measured.png>) · [保存页](<C:/dp-rel/tmp/novice-flow-1201/after/06-saved.png>) |
| 2. 成品刻录遇到已封盘 | 上下都提示换一张这批的空白盘。在等待换盘时做只读复检，换入空白盘后恢复勾选确认。同一份刻录文件继续可用。 | [桌面](<C:/dp-rel/tmp/novice-flow-1201/before/08-finalized-disc.png>) · [390](<C:/dp-rel/tmp/novice-flow-1201/before/08-finalized-disc-390.png>) | [桌面](<C:/dp-rel/tmp/novice-flow-1201/after/08-finalized-disc.png>) · [390](<C:/dp-rel/tmp/novice-flow-1201/after/08-finalized-disc-390.png>) · [英文](<C:/dp-rel/tmp/novice-flow-1201/after/08-finalized-disc-en.png>) |
| 3. 保存后用刚标定的批次 | 保存页提供「用刚标定的这批盘继续做图」。从新作品进入时回到原表单，保留作品名并选中保存的批次；从盘库等入口进入时可以打开已选中该批次的新作品。本卡复现了关闭原标签页后在同一浏览器配置中新开标签页，再继续原作品。 | [保存页](<C:/dp-rel/tmp/novice-flow-1201/before/06-saved.png>) · [走查再次打开新作品](<C:/dp-rel/tmp/novice-walk/shots/s1-zh-15-new-measured.png>) | [保存页](<C:/dp-rel/tmp/novice-flow-1201/after/06-saved.png>) · [恢复表单](<C:/dp-rel/tmp/novice-flow-1201/after/07-work-restored.png>) |
| 4a. 生成测量镜像 | 没有进度时只显示阶段，正文说明文件在后台继续生成。 | [生成中](<C:/dp-rel/tmp/novice-flow-1201/before/02-generating.png>) | [生成中](<C:/dp-rel/tmp/novice-flow-1201/after/02-generating.png>) |
| 4b. 封盘和回读 | 写入百分比标上「写入进度」。封盘、抽查回读各有阶段文字，未知的剩余时间不显示成 0:00。 | [封盘](<C:/dp-rel/tmp/novice-flow-1201/before/03-finalizing.png>) · [回读](<C:/dp-rel/tmp/novice-flow-1201/before/04-reading-back.png>) | [封盘](<C:/dp-rel/tmp/novice-flow-1201/after/03-finalizing.png>) · [回读](<C:/dp-rel/tmp/novice-flow-1201/after/04-reading-back.png>) |
| 4c. 盘种和单位 | 标定与刻录的用户提示用「DVD-R」，中文容量用「扇区」，光驱的原始配置名收在详情。 | [检测结果](<C:/dp-rel/tmp/novice-flow-1201/before/01-disc-detected.png>) | [检测结果](<C:/dp-rel/tmp/novice-flow-1201/after/01-disc-detected.png>) · [英文刻录](<C:/dp-rel/tmp/novice-flow-1201/after/08-finalized-disc-en.png>) |
| 5. 390 宽的确认 | 勾选框在刻录页滚动区下方时，底栏显示「向下滚动勾选确认」。滚到确认框后，提示变为勾选后再滑动。 | [中文 390](<C:/dp-rel/tmp/novice-flow-1201/before/09-confirmation-390.png>) · [英文 390](<C:/dp-rel/tmp/novice-flow-1201/before/10-confirmation-en-390.png>) | [中文 390](<C:/dp-rel/tmp/novice-flow-1201/after/09-confirmation-390.png>) · [英文 390](<C:/dp-rel/tmp/novice-flow-1201/after/10-confirmation-en-390.png>) |

## 验收记录

- `node tests/test_novice_flow_browser.mjs` 在基点页面得到 **11 项预期失败**，修改后 **12 项通过**。最终场景使用 Disc Lab 的虚拟 X:、DLABR01 DVD-R，保留真实的虚拟写入、抽样回读、光驱读取和预设保存。测量镜像用稀疏测试文件，几何进程读取确定性的模拟随机块。成品刻录页只做预检和换盘。测试还断言新标签页重新接上同一个测量作业，继续时保留「我的测量作品」和 DLABR01。 [修改前断言](<C:/dp-rel/tmp/novice-flow-1201/before/assertions.json>) · [修改后断言](<C:/dp-rel/tmp/novice-flow-1201/after/assertions.json>)
- Python **47 通过**。命令为 `python -X utf8 -B -m pytest -n 2 "--ignore-glob=*b[l]ind*" --basetemp C:/dp-rel/tmp/novice-flow-1201/pytest-final -o cache_dir=C:/dp-rel/tmp/novice-flow-1201/pytest-cache tests/test_web_guidance.py tests/test_troubleshoot.py tests/test_webui.py`。
- 逐个执行 `node tests/<脚本>`。 `test_afterburn_browser.mjs` **24 项通过**，`test_burn_cancel_browser.mjs` **32 项通过**，`test_running_job_browser.mjs`、`test_shelf_nav_browser.mjs`、`test_flow_navigation_browser.mjs`、`test_newplan_disc_browser.mjs` 均退出 **0**，`test_photo_wire_browser.mjs` **1 项通过**，覆盖确认照片结果后显示勾。 [浏览器日志](<C:/dp-rel/tmp/novice-flow-1201/test-logs/>)
- 逐个执行 `node tests/<脚本>`。 `test_burn_page.cjs`、`test_burn_cancel.mjs`、`test_calibration_capacity.mjs`、`test_photo_wire.mjs`、`test_rwb_flow.mjs`、`test_start_guide.mjs` 均退出 **0**。其中刻录停止单测 **3 通过**，标定和新作品流程 **8 通过**。
- 浏览器用 `tests/browser.mjs` 启动 chrome-headless-shell。只读复检和写入都发生在虚拟光驱或测试替身中。测试前检查了 C、D 盘空间。Lab 按顺序运行，场景结束后清理虚拟盘和稀疏文件。实体光驱换盘、真实光驱的封盘耗时和手机实拍未测。从盘库直接标定后新建作品的入口未单独走查。英文抽查覆盖刻录提示和窄屏确认。

## 待维护者定

1. 三处有关检查盘的页面原文如下。

   - 标定保存页「下一步：刻检查盘，拍 3 张；之后去做图，刻成品。」
   - 盘库「可以设计和刻录。第一次用这台光驱和这批盘，建议先刻检查盘并拍照。」
   - 预览同时有「先刻一张检查盘」和「下一步：生成并去刻录」。

   建议统一成一句「第一次用这台光驱和这批盘时，建议先刻检查盘并拍照以修正沿轨位置偏差，已测量的 DVD 也可以直接生成刻录文件并跳过这项修正。」导入 DIS 或起步预设的适用条件请维护者确认。 [原走查](<D:/disc-probe/.claude/worktrees/novice-walk-1201/CARD_REPORT.md>)

2. 黑白作品的选区填充入口在「高级 · 手动配色」里。预览选择黑白刻录时，默认的「灯下的样子」仍可能显示彩色填充。建议由网页会话决定是否提供直达的黑白填充入口，以及是否让黑白模式默认展示文件实际采用的纹理。 [走查填充](<C:/dp-rel/tmp/novice-walk/shots/s1-zh-19-texture-controls.png>) · [走查预览](<C:/dp-rel/tmp/novice-walk/shots/s1-zh-26-generation.png>)

STATUS: DONE
