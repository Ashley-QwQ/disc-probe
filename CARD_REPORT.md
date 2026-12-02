# CD 标靶盘生成与刻录入口

工作分支为 `codex/cd-target-1201`，基点为 `74c0139`。所有刻录验收使用 Disc Lab 虚拟光驱 X:。

## 提交

- `2654b9b` 增加 `checkdisc --media cd`、可选 API 能力 `cd-photo-target`，以及保存测量后、盘库和大厅可到达的标靶入口。CD 用实测几何和可用的角度修正生成 Mode 2 Form 1 ISO，随后走现有刻录页。Windows 显示现有 IMAPI 命令，用户确认写完后进拍照。Linux 复用现有刻录确认与回读流程。同步更新中英手册及相关故障索引和测试。
- `41d25d4` 拍照页保留本次 CD 实测范围，端点按三位小数显示。浏览器测试等语言切换完成后再核对范围。

## 历史与字节对照

- `git log -S pn_burn`、`git log -S design_burn` 和 `git log --all --oneline -- '*checkdisc*'` 把模板追到 `c584121`，把仓库早期的 DVD 检查盘命令追到 `fc197be`。全分支日志和内容搜索找到研究分支的 `3f0d221`、`ecda702`，这两笔做的是后来带亮边和自检带的候选靶。11 月 30 日这六张照片实际用的是更早的 `cd-photo-359600.iso`，由本地离线脚本 `make_cd_photo.py` 生成。[历史制盘报告](<D:/dp-dev/tmp/cdphoto/REPORT.md>) · [11 月 30 日研究记录](<D:/disc-probe/docs/goals/pcal-cd/REPORT.md>)
- 新命令复用 `pcal.design_burn()` 的 20 µm 格心、七个 PN 环和辐条，保留旧靶的 `AA` 背景与 `0D` 图案。12 点 CARDB 箭头沿用历史位置与不含 `92` 的 MIX 纹理，仅在箭头轮廓覆盖相应格子。箭头半径 43.510–52.770 mm，落在标靶要求的已测可写区 26.2–57.2 mm 内，外侧留至 57.6 mm。生成沿用 CD 半帧采样写入和逆向 CIRC 抽样校验。标靶的沿轨补偿为零。 [数据面预览](<C:/dp-rel/tmp/cd-target-1201/cd-historical.preview.png>)
- 用 `python -X utf8 -B -m discprobe checkdisc --media cd --geo D:/disc-probe/results/geo-H-20261104-140801/summary.json --correction D:/disc-probe/evidence/cd-geo-20261104/full-2080rpm/correction_phi7.json --output C:/dp-rel/tmp/cd-target-1201/cd-historical.iso` 重建。历史拟合 `u=91043.34670478145`、`v=5.419976194604174`，假定位长 `277.66208524226016 nm`。旧、新镜像同为 **359,600 扇区、736,460,800 字节**。原始差异只在 ISO 9660 的 LBA 16、20。按 `tools/audit_colour_solver.py` 归零卷和目录日期字段后，整份镜像逐字节对照一致，涵盖 **736,450,560** 个非文件系统字节。
- DVD 默认路径在基点和修改后均用 `checkdisc --geo dvd-geo.json --output …` 生成同一份 2,250,000 扇区的测试镜像。输入 `u=180000`、`v=5.55`、位长 `133.3 nm`、实测范围 `24–58.2 mm`。两次均为 **4,608,000,000 字节**，按相同日期字段规则归零后哈希一致。pytest 还锁定了 128 扇区 DVD 夹具的归零哈希和已打包的图案哈希。

| 镜像 | 历史或修改前 SHA-256 | 修改后 SHA-256 | 两份归零后的 SHA-256 |
| --- | --- | --- | --- |
| CD | `1e02ae992f640122d3c2e11913f8c3c99a93c6ac1894ba04d4ce08d45b8d569b` | `b10b31898d273603098fb11b2b3e025712b6392aea5fb5709da31c7006da9f03` | `744696500cff2745fcac47b05b0119117fe38a5987626776957c4ba3112d6609` |
| DVD | `a9abe01741ed7b5c22fea4ea2efa2376311b9a99ac042d81bf33ba186c15c5a6` | `920b6dfb6dcc4767998a6f4455555dd3e324a82174df4554b5dcbf0e59ad9d4c` | `16a75d44985a4277f5e49cb0122d1905ec920cca7f2bfaa7ee6e43c1dc53307d` |

## 沿轨常数 L

| 输入 | 当前 `photo` 读数 | 应用判定 |
| --- | --- | --- |
| 新 ISO 载荷经逆 CIRC 取样渲染的两张合成照片，注入 +206 帧 | 单张 `+33.597797`、`+33.570685 mm`，整组 **+33.584241 mm / +205.705 帧** | `ok`，误差 **0.295 帧 / 0.0482 mm**，在既有 ±3 帧合成容差内 |
| 11 月 30 日的六张实拍，使用原版读图器和 `pn_burn` | 两张单独 `ok`，分别为 **+33.436179 mm / +204.798 帧**、**+33.280527 mm / +203.845 帧**。诊断合组值为 `+33.358353 mm / +204.321 帧` | `unsure`，原因 `photos_disagree`。两张读数的应用区间未形成可采用的一组 |

用 `python -X utf8 -B -m discprobe photo --run C:/dp-rel/tmp/cd-target-1201/real/geo-H-20261104-140801 --media cd --photos <六张原图>` 跑实拍。使用几何记录副本，结果写到本卡临时目录。 [实拍读数记录](<C:/dp-rel/tmp/cd-target-1201/real/geo-H-20261104-140801/photo.json>)

## 验收

- Python 主回归使用 `python -X utf8 -B -m pytest -n 2 "--ignore-glob=*b[l]ind*" --basetemp C:/dp-rel/tmp/cd-target-1201/pytest -p no:cacheprovider`，目标为 `test_cd_photo_target.py`、`test_checkdisc.py`、`test_photo.py`、`test_troubleshoot.py`、`test_pcal_assist.py`、`test_pcal_candidate.py`、`test_pcal_subsample.py`、`test_cell_size.py`、`test_perf2.py`、`test_discid.py`、`test_photo_l_image.py`、`test_gui_handshake.py`、`test_web_guidance.py`、`test_reshoot_burn.py`。**237 通过、2 跳过**。跳过项缺少仓库外的 DVD 靶参考数组和原始封存 JPEG。后续分别复跑 CLI 介质错误和故障索引定位，**2 通过**和**5 通过**。
- `node --test tests/test_cd_target_browser.mjs` 在最终实现上通过。Disc Lab 的 `LAB-A 1-01` 做测量盘，`LAB-A 1-02` 做标靶盘。标靶 **352,652 扇区、722,231,296 字节**。两次虚拟刻录各 **96 块一致、0 差异、0 不可读、0 未测**。拍照页打开并核对了 25.809–57.34 mm 的实测范围和标靶盘号字段。 [浏览器走查日志](<C:/dp-rel/tmp/cd-target-1201/shots/cd-target-browser.log>)
- `node --test tests/test_reshoot_browser.mjs` 通过。DVD 单次和两次刻录的补拍场景通过，补测容量场景同页和重开页面均采用照片并保存 **2,298,496 扇区**。全部浏览器走查使用 `chrome-headless-shell`。 [补拍证据](<C:/dp-rel/tmp/cd-target-1201/reshoot/reshoot-evidence.json>) · [同页容量](<C:/dp-rel/tmp/cd-target-1201/reshoot/capacity-same-page.log>) · [重开容量](<C:/dp-rel/tmp/cd-target-1201/reshoot/capacity-reopen.log>)
- `node --test --test-concurrency=2` 运行 `test_photo_wire_browser.mjs`、`test_photo_wire.mjs`、`test_photocal.mjs`、`test_gui_handshake.mjs`、`test_web_guidance.mjs`、`test_burn_cancel.mjs`、`test_shelf_nav_browser.mjs`，**23 通过、0 失败**。
- C、D 盘在开跑前和大测试前均检查过。Disc Lab 和镜像使用本卡的 C 盘临时目录，场景串行运行，结束后清理 Lab 和大镜像。

| 网页阶段 | 中文 | English |
| --- | --- | --- |
| 保存后生成标靶 | [截图](<C:/dp-rel/tmp/cd-target-1201/shots/01-saved-zh.png>) | [Screenshot](<C:/dp-rel/tmp/cd-target-1201/shots/01-saved-en.png>) |
| 换另一张同批空白盘并刻录 | [截图](<C:/dp-rel/tmp/cd-target-1201/shots/02-burn-zh.png>) | [Screenshot](<C:/dp-rel/tmp/cd-target-1201/shots/02-burn-en.png>) |
| 刻完进入沿轨常数拍照页 | [截图](<C:/dp-rel/tmp/cd-target-1201/shots/03-photo-zh.png>) | [Screenshot](<C:/dp-rel/tmp/cd-target-1201/shots/03-photo-en.png>) |

## 未测与待决

- 本轮实盘刻录、Linux 实机刻录、实盘箭头的可见性和局域网手机上传未测。浏览器的 CD 验收覆盖到拍照页，L 的读回由合成照片和历史原图独立验证。
- 本机拍照页截图仍显示走查 #14 的二维码提示以及 #18 的范围端点重叠。这两处沿用原来的拍照页面布局和提示逻辑。
- 盘库的已有标靶入口沿用直接选照。已离开网页的外部 CD 刻录来源可用手册中的 `photo` 参数补录。
- 本卡无待决项。

STATUS: DONE
