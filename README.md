<div align="center">

[English](README.en.md) | **简体中文**

<picture>
<source media="(prefers-color-scheme: dark)" srcset="docs/showcase/banner_dark.png">
<img src="docs/showcase/banner_light.png" width="100%" alt="disc-probe">
</picture>

<h3>让普通光驱自己测出一张盘的螺旋几何，再把图片刻到 DVD 或 CD 的数据面上。测盘不用拍照，校准照片由程序读，不用手工描点。</h3>

[![最新版本](https://img.shields.io/github/v/release/Ashley-QwQ/disc-probe?style=flat-square&color=a8693c&label=%E7%89%88%E6%9C%AC)](https://github.com/Ashley-QwQ/disc-probe/releases/latest)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776ab?style=flat-square)
![运行平台](https://img.shields.io/badge/%E5%B9%B3%E5%8F%B0-Windows%20%7C%20Linux-0078d6?style=flat-square)
![光盘](https://img.shields.io/badge/%E5%85%89%E7%9B%98-DVD%C2%B1R%20%7C%20CD--R-7262c6?style=flat-square)
[![许可证](https://img.shields.io/badge/%E8%AE%B8%E5%8F%AF%E8%AF%81-GPL--3.0--or--later-blue?style=flat-square)](LICENSE)
[![Stars](https://img.shields.io/github/stars/Ashley-QwQ/disc-probe?style=flat-square&color=5d5850)](https://github.com/Ashley-QwQ/disc-probe/stargazers)
[![实测征集](https://img.shields.io/badge/%E5%AE%9E%E6%B5%8B%E5%BE%81%E9%9B%86-DIS%20%23107-ba4765?style=flat-square)](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107)

</div>

---

下载并解压后，双击启动文件就能打开图形界面，测盘、画图、拍照校准和刻录都在里面一步步做完，见[图形界面](#图形界面)。不想装东西就用[免安装包](https://github.com/Ashley-QwQ/disc-probe/releases/latest)；命令行也能做全部步骤。

测盘只靠光驱的读取时间。DVD 测完就能刻图，再刻一张检查盘用手机拍几张，可以核对和修正偏差。CD 有一个计时测不到的量，需要刻一张标靶盘来拍。

大厅传真机会联网，从 [GitHub Raw](https://raw.githubusercontent.com/Ashley-QwQ/disc-probe/main/news/news.json) 或 [jsDelivr](https://cdn.jsdelivr.net/gh/Ashley-QwQ/disc-probe@main/news/news.json) 只下载报纸和附件、不上传；命令行也可用 `python -m discprobe news`，见[数据来源](docs/fax-news.md)。

## 效果预览

<img src="docs/showcase/qingming5um_overview.jpg" width="75%" alt="每张特写的拍摄位置，画在刻盘所用 ISO 的渲染图上，旁边是同比例的 550 ml 矿泉水瓶">

这张《清明上河图》盘用约 4–6 µm 的格子画。上图是下面每张特写的拍摄位置，画在刻这张盘所用 ISO 的渲染图上（亮的是 `92` 纹理，暗的是 `A5`），旁边是同比例的 550 ml 矿泉水瓶。我们没有显微镜，特写是手机加一只倒装的单反镜头拍的。每张的放大倍率不一样，镜头里那块圆形视野约 5–23 mm 宽。每张的比例和位置是把照片和设计图逐张匹配算出来的，都加了比例尺。单个格子仍在手机能分辨的尺度附近或以下。颜色只是光盘本身的衍射。

<img src="docs/showcase/qingming5um_1_wide_pair.jpg" width="85%" alt="虹桥和人群">

1 · 虹桥和人群 · 视野约 23 mm

<img src="docs/showcase/qingming5um_2_houses_pair.jpg" width="85%" alt="牛车和房屋，旁边是两圈之间的空隙">

2 · 牛车和房屋，旁边是两圈之间的空隙 · 视野约 12 mm

<img src="docs/showcase/qingming5um_3_roof_pair.jpg" width="85%" alt="屋顶和两圈之间的空隙">

3 · 屋顶和两圈之间的空隙 · 视野约 5 mm

<img src="docs/showcase/qingming5um_4_street_pair.jpg" width="85%" alt="街道和城门">

4 · 街道和城门 · 视野约 6 mm

<img src="docs/showcase/qingming5um_5_figures_pair.jpg" width="85%" alt="街上的人和瓦屋顶">

5 · 街上的人和瓦屋顶 · 视野约 6 mm

<img src="docs/showcase/qingming5um_6_trees_pair.jpg" width="85%" alt="老柳树，每根枝条都画出来了">

6 · 老柳树，每根枝条都画出来了 · 视野约 12 mm

<p>
<img src="docs/showcase/qingming_title.jpg" width="42%" alt="刻在 DVD-R 数据面上的《清明上河图》题字和局部">
<img src="docs/showcase/qingming_full.jpg" width="55%" alt="整张盘上的《清明上河图》，排成内外两圈">
</p>

上面两张是更早的一张《清明上河图》盘，格子约 20 µm，刻在 Ritek F1 DVD-R 上，这是直出的结果：几何全部来自读取计时，这张盘只刻了一次，没有试刻、拍照标定或扫描修正。照片是手机拍的，只裁到盘面、缩小并模糊了背景。

## 原理

往数据面刻图，要知道第 N 个扇区落在盘上的哪个角度。每批盘的轨距和位长都有极小的差别，绕几万圈累积下来，图就会扭成漩涡。常见的办法是刻一张标定图，拍照描点，再反复修正。

disc-probe 让光驱来量。盘匀速转动时，一个扇区读完的时刻，就是它转到读取头下的时刻。所以轮流读两个扇区，把完成时间的差换算成角度，就知道它们在盘上隔了多远。一次只能测出 360° 以内的余数，所以从近到远逐级测，每一级都用前面的结果预测整圈数，DVD 测 22 级、CD 测 36 级就能覆盖全盘。

<picture>
<source media="(prefers-color-scheme: dark)" srcset="docs/showcase/how_it_works_zh_dark.svg">
<img src="docs/showcase/how_it_works_zh_light.svg" width="100%" alt="示意图：轮流读两个扇区，把时间差换成角度，再由近到远逐级测">
</picture>

这套测量只发读取类命令。测完可以直接生成 ISO，也可以导出 [DiscImageStudio](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio) 预设。

<a name="网页"></a>

## 图形界面

界面是一个在你电脑上运行的本地网页，不用记命令。

- **打开**：解压所选免安装包。Windows 双击 `Start (Windows).bat`，Linux 运行 `bash start-linux.sh`。服务使用包内的 Python 和依赖。启动器优先打开原生窗口；Linux 的 GTK 安装方法见 [Linux 安装说明](INSTALL-linux.md)。从源码运行 `python -m discprobe app`。原生窗口不可用时会打开浏览器，也可直接运行 `python -m discprobe webui --open`。服务会打印带令牌的地址，Linux 无图形桌面时可使用该地址。首选端口为 8765，被占用时自动换到空闲端口。
- **查看和停止**：`python -m discprobe webui status` 查看服务和光驱持锁状态，可加 `--json`。在大厅点“退出”，或运行 `python -m discprobe webui stop`。有任务时会提示正在进行的任务，`stop --force` 仅在没有光驱写入时允许。关闭原生窗口后任务继续，再次启动即可回来。前台运行 `webui` 时，关掉它的终端会停止该服务。
- **启动选项**：`--local-only` 把服务限制在本机，`--no-drives` 或 `DISC_PROBE_NO_DRIVES=1` 用于离线设计。再次启动时如果参数不同，命令会打印已有实例的地址并提示先用 `webui stop`。
- **新手引导**：大厅里点"看看怎么刻"。它说明每张盘各做什么，并标出你做到了哪一步。DVD 测完就能直接刻图，图歪了再刻检查盘拍照；CD 要先拍照校准。
- **设计**：导入图片，摆放位置，分图层，调明暗，先看看刻出来大概是什么样。作品存在本机的作品库里，关掉网页也不会丢。
- **拍照校准**：DVD 刻检查盘，数据 CD 刻标靶盘。用同一个局域网的手机扫码，或从电脑添加照片。每张之间转动盘片，程序会指出需要重拍的照片。拍照、盘号和采用条件见[手册](docs/MANUAL.md#给检查盘或标靶盘拍照)。
- **光栅组**：在 DVD 编辑器里给两到三张图片编组，设好各自的倾角，成品随盘面倾斜切换图案。见[光栅卡说明](docs/grating-card.zh.md)。
- **新闻传真机**：打开后获取报纸，也能查阅社区标定提示。见[手册](docs/MANUAL.md#新闻传真机与社区提示)。
- **和 DiscImageStudio 互通**：可以导入、导出它的预设，继续用它设计和刻录。

检查盘的图案是按 RITEKF1 DVD-R 选的；一批 MCC 03RG20 的检查盘也用手机读出来了，其他盘还没有确认。哪些手机、系统和流程实际测过，见[发布说明](https://github.com/Ashley-QwQ/disc-probe/releases/latest)。灯下视图里的颜色和特效只是预览，不代表刻出来的颜色。

同一个发布版里还有一个独立的包 **Disc Lab**，是虚拟光驱练习台，没有光驱也能把全流程模拟走一遍。

## 快速开始

下面是命令行的做法。

> 如果你在 2026-11-06 之前用 `--correction` 导出过预设，修正可能没有生效。更新后重新导出就行，不用重新测盘。

要准备同一批的空盘。最少要几张：DVD 2 张（测量、刻图），CD 3 张（测量、标定、刻图），这是一次就刻对的情况。建议备 4 张。DVD 测完直接刻图，不用拍照；图歪了，再刻一张检查盘，拍照看偏了多少，第 4 张是校正后的成品。CD 一定要先拍照校准，误差大时第 4 张才是成品。照片拍坏了只要重拍，不用重刻。测量盘刻好后不能再刻图，但可以留着，同一批的盘以后不用再刻一张。另外需要 Windows 或 Linux 和一台能刻录的光驱。使用源码、core 包或通用 wheel 时，需另外准备 Python 3.11 或更新版本。macOS 见[实践报告表](#有实践报告的光驱)下方的移植版本。下面以 DVD 为例，CD 见后面的 [CD 路线](#cd-路线)。

也可以不用 git，到 [Releases](https://github.com/Ashley-QwQ/disc-probe/releases) 下载打包好的版本，选标着 Latest 的那一个：

- **免安装包**：只用 Windows x86_64 选 `disc-probe-<版本>-win64.zip`（<!-- size:win64 -->约 145 MB<!-- /size -->），只用 Linux x86_64 选 `disc-probe-<版本>-linux-x86_64.zip`（<!-- size:linux-x86_64 -->约 190 MB<!-- /size -->），两个平台都用或不确定时选 `disc-probe-<版本>-full.zip`（<!-- size:full -->约 295 MB<!-- /size -->）。包内自带所选平台的 Python 3.13 和依赖。Linux 需要 glibc 2.28 或更新。
- `core`：只有 disc-probe，要你已经装好 Python。解压后在文件夹里运行 `python -m pip install -r requirements.txt`，再运行下面的 `selftest`。

Windows 上用管理员身份打开终端，安装依赖，并用模拟驱动器确认环境正常。不方便用管理员身份时，在读盘的命令后加 `--transport imapi`：它经 Windows 自带的 IMAPI2 刻录接口（`IDiscRecorder2Ex`）发同样的命令，普通用户即可；默认的 `auto` 在 SPTI 被拒时会自动改用它。

Linux 上经 `SG_IO` 直接给 `/dev/sr0` 发命令，不需要额外的包，`--drive` 写 `/dev/sr0`（或 `sr0`）。用户要能读写这个设备，通常加入 `cdrom` 组即可。盘被自动挂载也能测，不用先卸载；`/dev/sr0` 被别的程序独占时，程序会改用对应的 `/dev/sgN`。`timing` 和 `geo` 会尝试实时调度（`SCHED_FIFO`），这需要 root 或 `CAP_SYS_NICE`，做不到就退回普通优先级。`--transport` 只在 Windows 上有意义。

我们自己的 Linux 机器没有光驱，没测过实盘，也没从界面里刻过盘。已有用户在 Linux 上测盘并刻图成功，见[实践报告表](#有实践报告的光驱)。若程序回退到 `/dev/sgN`，用户也需要读写该设备的权限。

```bash
git clone https://github.com/Ashley-QwQ/disc-probe
```

```bash
cd disc-probe
```

```bash
python -m pip install numpy pillow scipy opencv-python-headless
```

```bash
python -m discprobe selftest
```

如果看到 `No module named discprobe`，多半是还没进入这个文件夹：先运行上面的 `cd disc-probe`，后面的命令都在这个文件夹里运行。

不确定下一步跑什么，就运行 `guide`。它读 `results` 文件夹，列出哪些步骤做过了、现在到了哪一步，并打印下一条命令，不碰光驱。第一次运行时会问要不要看一遍新手教程，以后想看就运行 `python -m discprobe tutorial`：

```bash
python -m discprobe guide
```

第一次用，或者不想记命令，可以直接打开引导控制台：

```bash
python -m discprobe menu
```

不带参数运行 `python -m discprobe` 在终端里也会打开它。全屏界面里用上下键选步骤，Enter 看详情，`r` 直接运行，`e` 改命令行，`:` 搜索全部命令，`?` 看按键。选中的步骤和底部按键带背景色，当前步骤有「现在到这里」标签；支持链接的终端里，标题栏的结果文件夹和说明书可以直接点开（按住 Ctrl 点击）；Windows Terminal 和 cmd.exe 里都能用鼠标：点选步骤、点 Run/Edit/Copy 按钮或底部按键即可运行或切换，不必按顺序。每一步都显示为什么要做、大概要多久和要运行的确切命令；运行前会把命令完整打印出来。它只用 Python 自带的功能，没有新的依赖；管道和脚本里不会打开全屏界面，要文字版就用 `guide`。

在终端里，`timing` 和 `geo` 跑完会给一句结论，每条命令跑完也会打印下一步可以直接复制的命令。系统是中文时，帮助、提示和测量输出都显示中文，也可以用 `--lang zh` 或 `--lang en` 指定；脚本和管道仍是英文，也没有这些结论和提示。其他用法见[手动使用](#手动使用)。

<img src="docs/showcase/cli_demo_zh.gif" width="100%" alt="终端动图：开屏光盘、下一步提示、测量进度行和等待时的小游戏">

*这是在模拟光驱上录的，不是真实测量。游戏的按键由脚本代按；测量时按 `g` 才会打开，按 `n` 换游戏。*

### 第 1 步：读空盘的可用扇区

先放一张空盘（和后面要刻的盘同一批），读它的可用扇区数。`disexport --sectors` 和 DiscImageStudio 的预设要用这个数；`random --sectors` 控制的是随机镜像本身的长度，另算。从已经刻过的盘上读回来的数可能偏大。`list` 之后、刻随机盘之前，`guide` 和引导控制台都会先让你做这步。

```bash
python -m discprobe info --drive H:      # Linux: --drive /dev/sr0
```

约几秒钟，同时会报告盘的类型（CD/DVD/BD）和写入速度。

### 第 2 步：刻一张随机数据盘

测量盘必须是普通数据，刻了图案的盘读不出来。生成镜像后，Windows 上在资源管理器里右键 `iso/random.iso`，选“刻录光盘映像”（双击只会挂载，不会刻录），并确认刻录机选的是你的光驱。Linux 上用命令行刻录工具，比如 DVD 用 `growisofs -dvd-compat -Z /dev/sr0=iso/random.iso`。

```bash
python -m discprobe random --output iso/random.iso
```

**刻录不可撤销。** DVD+R、DVD-R、CD-R 刻了就不能擦除，只有 RW 盘能擦。可用网页或 `burn` 刻 DVD 镜像，也可以用系统的刻录工具。开始前核对盘片、刻录机和文件。

### 第 3 步：看这台光驱能不能用

约 1 到 3 分钟。刻完托盘可能会弹出，先推回去，等几秒再跑。结果要是 `CAV`，抖动越小越好。只有一台光驱时，在终端里可以不写 `--drive`。

```bash
python -m discprobe timing --drive H:      # Linux: --drive /dev/sr0
```

### 第 4 步：测几何

约 5 到 30 分钟，盘的轨距不均匀时要多测一些点，会久一些。DVD 测 22 级，终端的进度行会显示走到第几级。

```bash
python -m discprobe geo --drive H:
```

读速会影响读取延迟，单一读速下随半径变化的延迟可能被拟合吸收，残差看不出来。DVD 默认请求 4x（5540 kB/s），因为 GH70N（NYA2）用这个速度测得的几何已经用网格盘验证，径向线偏差峰峰值为 0.106°。换光驱或读速时，建议在刻图前用相同设置测量，刻一张网格盘并扫描检查径向线是否笔直。

有些盘的轨距会缓慢变化。比如 RITEKF1 恒定轨距就够，`CMC MAG. AM3` 和一种 RITEK DVD+RW 则要二次修正（残差从 0.38°、0.61° 降到约 0.08°）。

如果残差显示轨距在变，`geo` 默认会加测，保存角度修正，再用其他半径的读数检查。通过后，生成镜像和导出预设都会自动用上。检查没通过时，如果程序给出 `geo --resume` 命令，就用原盘和原光驱继续。没有自动修正、残差又偏大时，`geo` 会比较恒定和二次轨距模型，或提示你运行比较命令。二次模型明显更好时，再像这样另写修正文件。

```bash
python tools/geo_polyfit.py results/geo-H-... --write-correction correction.json --order quadratic
```

### 第 5 步：生成图片 ISO，刻到同一批的空盘上

`--geo latest` 用最近一次可用的真实测量，会打印选中的是哪一次；也可以填结果文件夹或 `summary.json` 的路径。另写了二次修正文件才加 `--correction correction.json`。图片长边铺满 116 mm（可用 `--diameter-mm` 改）并保持比例，不足的地方留白。图片放在当前文件夹，或者写完整路径（有空格要加引号）。生成后程序会抽查扇区，和设计逐字节核对。

想先调整图片的位置、大小和角度，可以运行 `python -m discprobe edit my_picture.png`，在终端里用方向键摆放，保存后把下面的 `--picture my_picture.png` 换成 `--design my_picture.design.json`。

```bash
python -m discprobe image --geo latest --picture my_picture.png --output iso/picture.iso
```

在终端里，它结束时会画一张盘面缩略图，并提醒几乎全黑或全白、内容落在可绘制区域之外或盘中间、分辨率过低这类情况。这些只是提醒，不会阻止生成，判断的门槛也还没用真盘校准。刻之前先看预览图。刻完运行 `guide`，它会讲怎么看盘，以及看到不同结果该怎么办。

想继续用 DiscImageStudio 的话，可以导出预设。`--sectors` 填你这张盘的扇区数（对空白盘运行 `info` 会打印，DiscImageStudio 里也填这个数；填多了可能封盘失败），半径范围填 `geo` 实际测到的范围，另写了二次修正文件才加 `--correction correction.json`。`geo` 跑完打印的命令已经填好这些值。程序会打印和测量结果的转换误差，先看一眼再刻。加上 `--install` 会把预设直接加进 DiscImageStudio 的用户预设文件（`%LOCALAPPDATA%\DiscImageStudio\disc-presets.json`），重启 DiscImageStudio 后就能在预设列表里选到：写之前先备份成 `disc-presets.json.<日期>-<时间>.bak`，每次都是新名字，所以最早那份备份始终是安装任何预设之前的文件。文件里的注释和尾逗号能读，但写回时会去掉；模拟盘的结果、中途停下的结果和噪声太大的结果会被拒绝。它不写的字段会原样保留，但值已经不适用时（比如 `usableSectors` 大于这次的扇区数）会删掉并提示，否则 DiscImageStudio 会因为这一个字段整个文件都读不了。预设的 id 和显示名默认是 `discprobe-cd`、`discprobe-dvd-r` 和 `CD (drive-timing calibration)`、`DVD-R (drive-timing calibration)` 这类，用 `--id`、`--name` 换成自己的：id 相同就是更新那一条（值不同要加 `--replace`），id 与内置预设相同时用户预设会盖过那条内置预设。不加 `--install` 则只生成 JSON，需要手动填：新建工程，填内外半径、扇区数和一二三次项：

```bash
python -m discprobe disexport --geo latest --sectors 你的扇区数 --r-min 25.8 --r-max 54.5 --output dis_preset.json
# 或者直接写进 DiscImageStudio 的预设列表（重启后生效）：
python -m discprobe disexport --geo latest --sectors 你的扇区数 --r-min 25.8 --r-max 54.5 --install
```

### 第 6 步：看盘和拍照

盘面像一面镜子，看到和拍到的主要是它映出来的东西。正对着看只会映出你自己，屋里的灯和亮的墙也会把图盖住，所以刻好的图不一定一眼看得到。彩虹"披萨片"是出厂导槽的衍射，不是刻上去的。小而亮的光源紧挨着眼睛或相机时，图像整盘可见。

<img src="docs/showcase/lighting_setup_zh.png" width="80%" alt="两种打光对比：开着灯直接拍，盘面发白；关灯只用一盏小灯，盘稍微歪一点，图才显出来">

1. 关掉屋里的灯，只留一盏小灯。手机手电筒也行，或者把显示器调成黑底，中间开一个小白方块。
2. 灯放在手机旁边，都离盘远一点。约 1 米最好，放不下就尽量远。
3. 盘稍微歪一点，让它映出的是暗处，不是灯。在屏幕上慢慢转动，盘面一暗，图就会显出来。
4. 手机对焦后，把曝光往下拉一点。
5. 盘后面和手机后面尽量是暗的，手也别离盘太近。

这是我们在 DVD 上试过的方法。手边有平板扫描仪的话扫一张也行，扫描不受屋里反光的影响。

### CD 路线

数据 CD 还有一个计时测不到的沿轨常数，所以要多刻一张标靶盘。网页可直接[拍照校准](docs/MANUAL.md#给检查盘或标靶盘拍照)。下面演示另一条路线，测完导出预设，交给 [DiscImageStudio](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio) 精细标定。网格盘、纹理环等做法见[使用手册](docs/MANUAL.md#cd-r纹理计时与刻图)。

1. 刻测量盘，用第 1 张空盘。在 GH70N 上 8x 约 11 分钟。刻完托盘会弹出，`-Reload` 只是再把它收回来，不会提前打开托盘；超薄光驱要自己推回去。

   ```bash
   python -m discprobe random --media cd --output iso/cd-random.iso
   ```

   ```bash
   powershell -ExecutionPolicy Bypass -File tools/burn_imapi.ps1 -Drive H: -Iso iso/cd-random.iso -Speed 8 -Burn -Reload
   ```

   Linux 上，`random`、`image`、`tiles`、`rings` 加 `--media cd` 时会在 ISO 旁边多写一个 cdrdao 的 toc 文件（如 `iso/cd-random.toc`），用 `cdrdao write --device /dev/sr0 iso/cd-random.toc` 刻录。toc 按 ISO 生成时的扇区格式刻，默认是 Mode 2 Form 1，和 IMAPI2 一样。测量盘和图案盘都这样刻。`xorriso` 和不加参数的 `cdrecord` 写的是 Mode 1，图案纹理会变成噪声（`xorriso` 根本写不了 Mode 2 Form 1）。cdrdao 加 Mode 2 Form 1 toc 由 FanJZSS 在 Windows 上、nikolavel04 在 Linux（Lite-On iHAS122，测量盘和图案盘）上用实盘验证过。用过的 CD-RW 要先 `wodim blank=fast`，否则 cdrdao 会报 `Cannot set write parameters mode page`；桌面会自动挂载刻好的盘，擦盘或刻录前先 `udisksctl unmount -b /dev/sr0`。

2. 测量，`timing` 约 1 到 3 分钟，`geo` 约 5 到 30 分钟，通常按 36 级安排，轨距不均匀的盘更久。`timing` 说不是 CAV 时，按它的提示换速度，`geo` 也用同一个速度。`timing` 跑完打印的 `geo` 命令更短，用默认的测量范围，也能用；这里写全是为了测到更大的半径。

   ```bash
   python -m discprobe timing --media cd --drive H: --speed 1411
   ```

   ```bash
   python -m discprobe geo --media cd --drive H: --speed 1411 --host-delay-ms 35 --ranges 2000-356000
   ```

3. 导出预设。`geo` 跑完打印的 `disexport` 命令已经填好数值，直接复制。其中 `--sectors` 可能只是测量盘刻了多少，所以放一张空盘跑 `info`，不一样就改成 `info` 的数，DiscImageStudio 里也填这个数。有用户[报告](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19442161)它的“从光盘读取”给的数偏大，照它填封盘失败，所以不要用那个数。加上 `--install` 可以直接写进它的用户预设文件（写前备份成 `disc-presets.json.<日期>-<时间>.bak`，不会覆盖上一份；模拟盘、中途停下和噪声太大的结果会被拒绝），重启后就能在预设列表里选到。预设的 id 和列表里显示的名字用 `--id`、`--name` 改，默认是 `discprobe-cd` / `discprobe-dvd-r` 和 `CD (drive-timing calibration)` / `DVD-R (drive-timing calibration)`。
4. 精细标定，用第 2 张空盘。在 DiscImageStudio 里选刚导入的预设（没加 `--install` 就手动填入），到辅助标定页选精细标定，新建标靶，刻盘，拍照矫正，描点，反推并应用，再保存为预设。步骤见它的[辅助标定说明](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/blob/main/docs/CALIBRATION.md)。
5. 用这组参数在 DiscImageStudio 里刻图，用第 3 张空盘。

<a name="光驱兼容表"></a>

## 效果

### 几何精度

<img src="docs/showcase/grid_lines_zoom.jpg" width="60%" alt="网格盘扫描的局部，线条笔直">

这是网格测试盘的局部，600 dpi 平板扫描，高通处理后约 38 mm 见方。这张盘同样只用计时结果、只刻一次（HL-DT-ST GH70N，Ritek F1 DVD-R）。8 张扫描量得 25–54 mm 内的转角峰峰值 0.11°，rms 0.03°。在 50 mm 半径处，0.03° 大约是 0.03 mm。

<img src="evidence/figures/bending_before_after.png" width="75%" alt="三张网格盘的转角随半径的变化">

图中绿线是这张盘。测量方案是[刻录前预先登记](docs/PREREG_remeasure.md)的。

### 细节

<img src="docs/showcase/dense_motifs.jpg" width="75%" alt="微距照片：不可能三角形、小人和最上方的三线组">

密铺盘的微距照片，也是只刻一次。不可能三角形宽 4.2 mm，小人高 6.8 mm，最上方是测线宽用的三线组。肉眼能看清最小的 1 mm 三角形，它每条边约 0.15 mm 宽。600 dpi 扫描能分开 0.12 mm 的线，0.08 mm 勉强，再细就到扫描仪的极限了。

<img src="docs/showcase/ltva1_microscope_1px.jpg" width="32%" alt="显微镜照片：1 像素（5 µm）棋盘格"> <img src="docs/showcase/ltva1_microscope_2px.jpg" width="32%" alt="显微镜照片：2 像素（10 µm）棋盘格"> <img src="docs/showcase/ltva1_microscope_3px.jpg" width="32%" alt="显微镜照片：3 像素（15 µm）棋盘格">

能刻多细？LTVA1 把一张 23,200 × 23,200 像素（每像素 5 µm）的测试图刻在 Ritek DVD+R 上（LG GU70N），再用显微镜看（10 倍物镜、16 倍目镜、2 倍增倍镜）。每块图案旁边的数字是它的像素大小，中间那张的"2"是上下颠倒、左右镜像的。2 像素（10 µm）和 3 像素（15 µm）的棋盘格分得很清楚；1 像素（5 µm）的线条还能分开，但带颗粒，棋盘格处在临界。作为对比，DiscImageStudio 的 8192 像素画布约 14 µm 一像素。这次用的是临时改过的版本（5 µm 格子、每字节采样一次），正式版里还没有这么细的选项。照片来自 LTVA1 在 [DiscImageStudio #108](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/108#discussioncomment-19463898) 的分享（[说明](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/108#discussioncomment-19464147)），应本人要求放在这里。

### 颜色（实验中）

可以把自己的照片或插画刻在 DVD 的数据面上。反复写入同一段数据会形成光栅。程序按设计机位逐格挑纹理，让闪光灯照出的颜色尽量接近原图。手机或盘一动，颜色就会变。实盘颜色目前只在 RITEKF1 DVD-R 搭配 GH70N 上验证过。

<img src="docs/showcase/colour4_photo_dark.jpg" width="62%" alt="彩色测试盘实拍，红绿色块和亮蓝光带同时可见">

这是早期彩色测试盘的实拍。想用自己的图，见[彩色 DVD 刻图](docs/colour.zh.md)。指南包含网页截图、从图片到刻录的命令、手机机位和常见问题。

第一次可用轮廓清楚、色块较大的 PNG 或 JPEG。导出 Display P3、Adobe RGB 或 Rec.2020 图片时，保留内嵌的 ICC 配置文件。「彩色图」导入时会提示用哪个配置文件转换为 sRGB。配置文件读不了时，会提示并按 sRGB 读取。没有内嵌配置的图片也按 sRGB 读取。

### 其他光驱和盘

- 同一种 RITEKF1 盘上，我们的计时结果和 bczhc 独立的拍照标定（[DiscImageStudio #53](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/53)）相差约 ±0.05°。
- 一台约 15 年前的笔记本光驱（PLDS DS8A8SH，SATA 转 USB）测出的几何，和我们的 GH70N 相差约 0.05° rms。
- CMC CD-R 需要多做一步：计时测不出数据沿轨道的绝对位置，要刻一张网格盘来定这个常数。在 GH70N 上它约为 206 帧，用第二张盘验证后只剩 +0.6 帧。这批盘的轨距还有波浪，第二张盘残余 0.16° rms。

## 有实践报告的光驱

这里只列已经有人测过的光驱，没列出的也可能能用，先跑一次 `timing` 就知道。数据大多来自 `timing`。欢迎在 [DiscImageStudio discussion #107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) 补充。

### 已刻图成功

这些多半是用户反馈，看的是成品，大多没有量化图像误差。

| 光驱 | 盘 | 结论 | 来源 |
|---|---|---|---|
| HL-DT-ST GH70N（NYA2） | Ritek F1 DVD-R | 测量和刻图都已验证，首刻约 0.1° | 本仓库 |
| HL-DT-ST GH70N（NYA2） | CMC CD-R | 用 `--speed 1411`；沿轨道常数已用两张网格盘验证 | 本仓库 |
| HL-DT-ST DVDRAM GH24NSD1 | Verbatim DVD+R AZO | 默认写入速度刻测量盘时光驱卡住，改成 4x 就刻完了；用 disc-probe 标定后，图几乎完全对齐（用户反馈，无量化图像误差） | SLJ，DIS Discord |
| HL-DT-ST GU70N（LS20） | 换过标签的 Ritek DVD+R（`RITEK/F16/1`，内圈 `VR5F16-01294`） | 标定一张，把系数填进 DIS，第二张就刻出了图（用户反馈，4x，无量化图像误差） | LTVA1，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19461627) |
| MATSHITA BD-MLT UJ260AF（macOS） | RITEKF1 DVD-R | `geo` 和 `disexport` 跑通，已有人用它刻图成功 | NaiveTomcat，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| MATSHITA BD-MLT UJ272 | RITEKF1 DVD-R | 预设直接填进 DIS，十字线又直又垂直（目测），也刻出了成品图 | domerawind，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19421274) |
| HL-DT-ST GP90NB70 | `CMC MAG. AM3` DVD-R | 恒定轨距预设刻图，最高 8x 下也清晰成像（照片待补） | li-yifei，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19410771) |
| HL-DT-ST GP57EB40 | `CMC MAG. AM3` DVD-R | 预设经 DIS 刻图，轮廓和设计一致；抖动是目前报告里最低的 | MasterMT9，[disc-probe #1](https://github.com/Ashley-QwQ/disc-probe/issues/1) |
| HL-DT-ST GP65NB60 | 铼德 DVD+RW（`RITEK/004/48`） | 用 `--speed 3324`，要带二次修正。加 `--ranges 10000-2290000 --chi2-abort 100` 测到 24–58 mm，修正后刻图成功，最外圈径向线略翘（用户反馈，无量化图像误差） | FanJZSS，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19445201) |
| PIONEER DVR-S21（PA01） | DVD-R（`MCC 03RG20`，真伪不明） | 用 `--speed 22160`。同一张图用 `image` 的 ISO 和 DIS（16x CAV，直接填 disc-probe 的预设）各刻一张，都没有可见偏差，DIS 那张可能略有缩放。之前 DIS 精细标定没有出线 | Lakida0，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19434982) |
| HL-DT-ST SP80NB80（RC00） | DVD-R，Verbatim AZO（`MCC 03RG20`） | 用 `--speed 3324`（约 1432 rpm）。`geo` 跑通，再用 DIS 精细标定，一共刻了 5 张盘后图案对上了（用户反馈，无量化图像误差）。这台光驱读 `CMC MAG. AM3` 时不适合，见下 | Sliicy，[DIS #171](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/171) |
| HL-DT-ST GHB0N（JE01） | Banana DVD-R（`MCC 03RG20`） | 用 `--speed 5540`。`geo` 跑通，手调后的参数刻出的圆环和径向线规整（用户反馈，无量化图像误差）。和先锋 DVR-S21 测的同内圈编码的盘相差约 0.05° rms | dhao2001，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19438546) |
| HL-DT-ST GHB0N（1.00） | CD-R（ATIP 97:15:17） | 用 `--speed 8467`（`706` 是 CLV，不能测）。这张盘弯得厉害，修正量峰峰 528°；修正后独立检查 0.47° rms，用 disc-probe 直接出图，刻出来没有歪（用户反馈，无量化图像误差）。DIS 预设跟不上，最多差 22° | HoneyDragon1016，[disc-probe #68](https://github.com/Ashley-QwQ/disc-probe/issues/68) |
| 联想 PLDS DS8A8SH（KL31） | 羽毛/旭宇达 DVD+R | 之前拍照分析卡住，用预设刻图成功 | anyezhixie，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19426856) |
| Slimtype DS8A3S（HA28，SATA 转 USB） | 纽曼 DVD+R（`AML/003/1`，内圈 `6P164`） | 用 `--speed 2770`。`geo` 带修正后独立检查 0.18° rms；刻出的网格盘径向线整体平直，外圈略有起伏。和同一台光驱上 DIS 拍照精标的结果相差 0.168° rms（用户实测）。3× 以上读速不能用 | SydneyOwl，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20799844) |
| PLDS DU8A6SH（macOS） | 绿联 DVD+R（`MCC 004`） | 导出 ISO 用系统刻录（3x）出图正确；DIS 流式刻录选 2x 时出错，原因未查 | ShiroiTree，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| ASUS SDRW-08D2S-U | Verbatim CD-R | 用 `--speed 4234`；预设不做精细标定，最低速刻图，轮廓和原图一致 | moodyos，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19424471) |
| 联想 Ultraslim DVD（MD00，USB） | 铼德水蓝 CD-R（ATIP 97:24:01，内圈 `80 PG8A10`） | 用 `--speed 1411`。直接用 `geo` 测 DIS 刻的十字线音轨盘，导出的预设刻成品，原来的螺旋扭曲消失（用户反馈，无量化图像误差） | lh321325，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20791605) |
| ASUS SDRW-08D2S-U（B911，Linux） | Verbatim DVD+R | `geo` 加网格扫描修正后导出预设，刻图成功 | NO-ob，[disc-probe #6](https://github.com/Ashley-QwQ/disc-probe/issues/6) |
| Sony Optiarc AD-7201S | Memorex CD-R | `geo` 后再用 DIS 图像法精修才出图（之前试约 15 张未成） | pugod124，[disc-probe #2](https://github.com/Ashley-QwQ/disc-probe/issues/2) |
| HL-DT-ST BD-RE BU40N（1.05，Linux） | Verbatim DVD+R（`MCC/004/0`） | 用 `--speed 5540`，加二次轨距修正。预设直接填进 DIS，不做精细标定，十字线第一次就刻对：600 dpi 扫描量得四臂弯曲 −1.9° 到 +0.5°；照片也刻出来了 | AmmarkoV，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19864687) |
| LG BH10LS30 | Ritek BD-R 12x；Ritek DVD+R 16x | 4x CAV 测量。DIS 精细标定图要用 4x 刻（8x 时 DIS 刻录失败），标定线和直线对得上（用户反馈，无量化图像误差）。RayInk 生成的镜像 8x 也能刻，多半是 DIS 跟不上 8x | LTVA1，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20157099) |
| hp DVDWBD TS-LB23L（0600，USB） | RITEKF1 DVD-R | `geo` 用 `--speed 5540`，残差 0.084° rms。用预设刻了网格盘和成品图，径向线目测基本直（用户反馈，无量化图像误差） | Baizinico，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20264365) |
| Lite-On iHAS122（ZL0C，Linux） | Maxell DVD-R（`CMC MAG. AM3`）；Verbatim DVD+RW（`MKM/A02/0`）；Maxell CD-RW | DVD 用 `--speed 11080`，CD 用 `--speed 2822`（这台光驱的 8x 是 CLV）。AM3 不做精细标定就刻对了；DVD+RW 外圈线条略呈波浪，经拍照修正角度后变好；CD-RW 用 cdrdao 刻出了图（用户反馈，无量化图像误差） | nikolavel04，[disc-probe #67](https://github.com/Ashley-QwQ/disc-probe/issues/67) |

<details>
<summary>展开：能测、但刻图结果不完整或还没有报告的光驱，以及目前不建议用的组合</summary>

### 能测，刻图结果不完整或还没有报告

| 光驱 | 盘 | 结论 | 来源 |
|---|---|---|---|
| Slimtype DS8A9SH | CD-R（ATIP 97:15:17） | 抖动偏大（2.9–3.4°）。`geo` 跑通，两张盘校准成功（用户反馈） | kasumikira，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19415813) |
| PLDS DS8A8SH | RITEK ARITA DVD-R | Windows 和 Linux 上 `geo` 都跑通；Windows 上和 GH70N 相差约 0.05° rms | bczhc，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| ASUS DRW-24D5MT | DVD+R（`MCC/004/0`） | `geo` 跑通，恒定轨距 rms 0.29° | Disappear9，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| ASUS SDRW-08U9M-U（TF01） | DVD+R（`YUDEN000/T03/0`，内圈 `PSP686F`） | 用 `--speed 5540`。`geo` 跑通，带修正后独立检查 0.32° rms；预设经 DIS 出图，在 macOS 上用 drutil 刻成（用户反馈，无量化图像误差）。Windows 上两张网格盘中途失败（`0xC0AA0301`），原因未查 | Fachep，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20549977) |
| HP BD-RE BU20N | 联想 Thinkplus CD-R | 用 WindowsNoEditor 自己的探测程序测的，不是本工具，方法相同 | WindowsNoEditor，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| PLDS DU-8A5LH | 海存 POSO CD-R | 同样用他们的探测程序。整盘校准没问题，测局部细节不适合 | WindowsNoEditor，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| TSSTcorp SN-208FB（CH00） | DVD-R（`RITEKF1`） | 测量很好，和本仓库 GH70N 相差约 0.05° rms。普通数据盘能刻（最高 8x），但刻图案屡次失败（`0xC0AA0301`，从约 0.3 MB 到约 284 MiB），三种盘都试过。刻图建议换一台光驱 | Lakida0，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19435910) |

### 目前不建议用

这里说的是报告里那张盘和那个速度下的结果，换个条件不一定一样。

| 光驱 | 盘 | 结论 | 来源 |
|---|---|---|---|
| ASUS BW-16D1H-U | RITEK ARITA DVD-R；BD-R | `geo` 能跑完，但结果不建议用来刻图：27–54 mm 有约 9.5° 峰峰的偏差 | bczhc，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| PIONEER BDR-209M（8.50，BUFFALO USB 盒） | CD-R（ATIP 97:26:66） | 不能用来测。始终约 9704 rpm，请求降速无效；抖动内圈约 0.3 ms，中圈约 0.8 ms，外圈找不到周期。随机盘抽样读回全对 | KingJorjai，[disc-probe #1](https://github.com/Ashley-QwQ/disc-probe/issues/1) |
| HL-DT-ST SP80NB80 | DVD-R（`CMC MAG. AM3`） | 噪声太大，`geo` 在第二级停下，降速也不降。这是这台光驱的问题：同款盘在 GP90NB70、GP57EB40、iHAS122 上都测得正常 | Sliicy，[disc-probe #1](https://github.com/Ashley-QwQ/disc-probe/issues/1) |
| HL-DT-ST BD-RE WH14NS40（1.02） | DVD-R（Verbatim AZO 95101 2201-203） | 重新放盘后是 CAV，约 9280 rpm，`timing` 正常。设置 `--speed` 会变成 CLV，要重新放盘才恢复，所以 `geo` 要加 `--speed keep`：这样 22 个点全部测完，覆盖 25.7–54.2 mm，rms 0.29°，加螺距修正后 0.14°。这组参数还没刻过盘。用别人的参数刻图成功（1 张，用户反馈） | sanitysama，[#171](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/171#issuecomment-6711804614) |
| MATSHITA UJ8B1（用户标注 ThinkPlus GP90NS60） | 铼德 DVD+RW（`RITEK/004/48`） | `--speed 3324 --sectors 16` 把抖动从约 307 µs（`--speed 5540`）降到约 82 µs，但 29–33 mm 两次都有 5–10° 的局部跳动，`geo` 在那里停下。跳过这段后只覆盖 34–54 mm，rms 1.54°。后来同样的参数跑完了 25.6–54.4 mm，rms 0.54°，chi2/dof 4.2，加二次修正后约 1.5（[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19454690)） | Doctor-shengru，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19444762) |
| HP HLDS GUD0N | DVD-R（`CMC MAG. AM3`） | `geo` 能跑完，但 rms 3.7°，单点偏差最大约 8°，结果不可信 | Sliicy，[disc-probe #1](https://github.com/Ashley-QwQ/disc-probe/issues/1) |

<details>
<summary>完整数据：接口、缓存、转速、抖动和细节</summary>

| 光驱 | 接口 / 系统 | 盘 | 缓存 | 转速模式 | 单次抖动 | 备注 | 来源 |
|---|---|---|---|---|---|---|---|
| HL-DT-ST GH70N（NYA2） | SATA / Windows | Ritek F1 DVD-R | `fua` | CAV，4x 约 2830 rpm | 0.43–0.55° | 阶梯和刻图都已验证（首刻约 0.1°）；外圈约 53 mm 处会换转速档 | 本仓库 |
| HL-DT-ST GH70N（NYA2） | SATA / Windows | CMC CD-R | `fua` | CAV，用 `--speed 1411`（约 2080 rpm）；`--speed 2822`（3226 rpm）下 49.8 mm 以外完成时刻晚约 0.2 ms，不能用 | 0.5–0.76° | CD 阶梯可用；这条路径（IMAPI 刻录 + READ(12)）的沿轨道常数约 206 帧，已用两张网格盘验证（第二张残余 +0.6 帧）；这批盘的轨距有约 0.45° 峰峰的波浪 | 本仓库 |
| MATSHITA BD-MLT UJ260AF（1.01） | USB 3.0 / macOS（[discprobe-macos](https://github.com/NaiveTomcat/discprobe-macos)） | RITEK RiDATA 可打印 DVD-R（MID `RITEKF1`） | `fua` | CAV，2364 rpm | 0.65–0.87° | `geo` 和 `disexport` 跑通，参数见 [#87](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/87)，已有人用它刻图成功；和本仓库 GH70N 的 Ritek F1 结果在 25–58 mm 相差 0.13° rms（30 mm 以外在 ±0.2° 内）。FUA 重读固定两圈；SET CD SPEED 请求 4x 不换档；建议 `--sectors 16` | NaiveTomcat，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| MATSHITA DVD+-RW UJ8B1（D.03，用户标注 ThinkPlus GP90NS60） | Windows，接口未报告 | 铼德 ExcellentX DVD+RW 4X（`RITEK/004/48`），随机数据 | `fua` | CAV：不加 `--speed` 约 4691 rpm，`--speed 3324` 和 `--speed 5540` 都约 2354 rpm | 4691 rpm 下 2.79–9.81°；2354 rpm 下 1.50–6.06°（106–429 µs），加 `--sectors 16` 后 0.79–4.84°（56–342 µs） | 不建议用它测量。`geo` 开始时的抖动：`--speed 5540` 307 µs，`--speed 3324 --sectors 16` 82 µs，`--speed 5540 --sectors 16` 192 µs，转速相同，所以这台上 3324 更好。`--speed 5540 --reps 32` 能跑完，但 rms 2.68°，不确定度约 1.7°，28.9–32.7 mm 从 +5° 跳到 −8°。`--speed 3324 --sectors 16` 在 LBA 358368（约 31.8 mm）差 10° 后停下，同一段两次出问题，不太像随机噪声，原因未查，没有重刻对比。`--ranges 450000-1950000` 跳过这段后[跑完](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19444762)，覆盖 34.22–54.39 mm，不确定度 0.59°，rms 1.54°，χ²/dof 4.9，LBA 1949984 还差 3°。和 FanJZSS 在 GP65NB60 上测的同种盘在 34–54 mm 相差约 0.2° rms，在不确定度以内。。后来 `--speed 3324 --sectors 16` 跑完了 25.6–54.4 mm：rms 0.54–0.63°，chi2/dof 4.2–5.0，二次修正后约 1.4–1.5，垫不垫书差别在噪声范围内（[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19454690)） | Doctor-shengru，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19444762) |
| MATSHITA BD-MLT UJ272（1.02） | USB 2.0 转接 / Windows | RiDATA DVD-R 银面（`RITEKF1`，PW104），随机数据 | `fua` | CAV，2364 rpm（`--speed 5540`） | 0.61–0.80° | `geo` 跑通，恒定轨距 rms 0.28°，和本仓库 GH70N 相差约 0.15° rms。预设直接填进 DIS，没有额外校准，十字线又直又垂直（用户目测，无量化误差），也刻出了成品图。此前照片标定一直不成功 换用 Lakida0 的校准数据（扇区数 2295104）后[封盘正常](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19440415)，设了 4x 但实际全程 2x，网格和文字清楚（用户反馈）。 读 BD-R（MID `RITEK (000)`，光驱报成 BD-ROM）是恒定线速度，[`timing` 判不成 CAV](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19440933)：默认和 3324 约 1.6x，8990 和 26974 约 2.1x，`--cav` 没有作用。 铼德 mini DVD-R（`RITEKG04`）：测量盘刻 700000 扇区，`geo` 量到 24.44–36.02 mm，预设用 713936 扇区填进 DIS，2x [刻图成功](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19442161)，垂直线和 F 略弯，极小的字可读（用户反馈）。 同一台测铼德 e 时代 DVD-R（`RITEKF1`）：`geo` 22 级，rms 0.219°，chi2/dof 1.34，[和 RiDATA 的预设相差约 0.1° rms](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19442592)（峰峰约 0.35°），和本仓库 GH70N 约 0.07° rms，都在不确定度以内。 用 `disexport --sectors 2297888` 重新拟合的预设刻 RiDATA（`RITEKF1`），[封盘正常](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/183#issuecomment-6690200194)，实际 4x，图像正常（用户反馈，只有一张盘，未写明用哪台光驱）。比 2298496 少的 608 扇区是收尾要用的边界开销（TBO 592 加 BSGA 16），见 [DIS 作者的说明](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/183#issuecomment-6691519009)。 | domerawind，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19421274) |
| HL-DT-ST GP65NB60（PF00） | USB / Windows | 铼德 ExcellentX DVD+RW（`RITEK/004/48`），随机数据 | `fua` | CAV：不加 `--speed` 2355 rpm，`--speed 3324` 1432 rpm，`--speed 11080` 3596 rpm | 1432 rpm 下 0.23–0.29°（26–34 µs），2355 rpm 下 0.53–0.65°，3596 rpm 下 1.07–1.12° | 按角度算抖动很低，建议用 `--speed 3324`。1432 和 2355 rpm 的相位只差 0.17° 以内，3596 rpm 在 52 mm 附近差到 +0.97°。刻标定图案的盘读不出，要用随机数据盘。`geo` 22 级跑通（`--speed 3324`），恒定轨距 rms 0.61°、χ²/dof 10.8，二次轨距降到 0.078°、0.20，说明这张盘轨距有缓慢变化，要带修正。用带修正的预设以 2.4x 刻标定图，径向线只有一点点歪（用户目测）；之前手动刻十几次才看到径向线 配 CD-RW（AnyBurn 10x）：`disexport --along-track-frames -100` 和 DIS 精细标定只差约 2 帧，径向线看起来是直的（用户反馈）；两种刻法都在约 33–34 mm 有约 0.2 mm 的错位（从照片粗量）。 后来 `--speed 3324 --ranges 10000-2290000` 在内圈停下（拟合误差比 27），加 `--chi2-abort 100` 跑完 22 级，覆盖 24.20–58.09 mm，恒定轨距 rms 0.951°、χ²/dof 26.2，二次 0.092°、0.27。[带二次修正刻图成功](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19445201)，最外圈径向线略翘（用户反馈）。 | FanJZSS，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19445201) |
| HL-DT-ST GP90NB70（1.00，IO-DATA 外置） | USB / Windows | VHR12JP53SV4 DVD-R（MID `CMC MAG. AM3`），随机数据 | `fua` | CAV，2355 rpm（`--speed 5540`） | 0.25–0.28°（18–20 µs） | 抖动很低。`geo` 22 级和 `disexport` 跑通。恒定轨距 rms 0.38°，二次轨距降到 0.087°，说明这种盘轨距有缓慢变化。用户[后续反馈](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19410771)已用恒定轨距预设刻图，机器最高 8x 写速下也能清晰成像（照片待补，尚无量化图像误差）。FUA 重读三圈 | li-yifei，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| ASUS BW-16D1H-U（E116） | USB / Windows、Linux | RITEK ARITA DVD-R，随机数据；BD-R | `fua` | DVD：CAV，9204 rpm（请求 2770、5540 都不降速）。BD-R：内、中圈约 9705 rpm，外圈约 1655 rpm，第一次运行不稳，判为 mixed | 约 200 µs，不随转速变（DVD 10–14°，BD-R 2–15°） | `geo` 能跑完，但**结果不建议用来刻图**：和 [#53](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/53) 同一批盘的几何比，27–54 mm 有约 9.5° 峰峰的偏差（外圈 54 mm 处 +7.7°），和 50 mm 以外约 0.2 ms 的完成时刻跳变吻合 bczhc 的[排查报告](https://gist.github.com/bczhc/0323c1762b0d47a46b59159a83353703)：`SET CD SPEED` 接受但转速不变，`SET STREAMING` 被拒（5/24/00）。DVD-RW 固定约 4840 rpm，抖动 4.8–7.0°。拆机帖说它是 Pioneer BDR-209（SCSI 读不出，非实测）。建议测量换别的光驱，刻录仍可用它。 BD-R 请求 5540 时是[恒定线速度](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19441086)，约 2x。 | bczhc，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| PLDS DVD-RW DS8A8SH | SATA 转 USB / Windows、Linux（[bczhc/disc-probe](https://github.com/bczhc/disc-probe)） | RITEK ARITA DVD-R，随机数据 | `fua` | CAV，2388 rpm | Windows 0.52–0.88°（36–61 µs），Linux 1.37–1.62°（96–113 µs） | 约 15 年前的笔记本光驱。Windows 上 `geo` 跑通（22 点，rms 0.21°），和本仓库 GH70N 的结果相差约 0.05° rms，和 bczhc 的拍照标定（[#53](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/53)）在 5 个点上差 0.02–0.23°。Linux 上 `geo` 也跑通，和 GH70N 差 0.33° rms（27 mm 处约 −0.85°） | bczhc，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| 联想 PLDS DVD-RW DS8A8SH（KL31） | USB 3.0 / Windows | 羽毛/旭宇达 DVD+R，随机数据 | `fua` | CAV，2389 rpm（`--speed 5540`） | 默认转速 1.18–2.53°（56–120 µs） | `geo` 22 级跑通，恒定轨距 rms 0.178°，chi2/dof 0.82，不需要高阶修正。预设转换误差最大 0.001°。之前拍照分析卡住，用这个预设刻图成功（用户反馈，无量化图像误差） | anyezhixie，[DiscImageStudio [#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107)](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19426856) |
| Slimtype DVD A DS8A3S（HA28） | SATA 转 USB / Windows | 纽曼 DVD+R（`AML/003/1`），随机数据 | `fua`（2 圈，66.6 ms） | 都是 CAV：1×、2×、2.4× 约 1798 rpm，3×、4× 约 2315 rpm，6×、8× 约 3458 rpm | 2× 下 0.30–0.74° | 用 `--speed 2770`（2×）。两轮 `timing` 的平均相位最多差 0.262°；`geo` 约 46 分钟，恒定轨距 rms 0.451°，修正后 17 个留出点 0.180°，最大 0.446°（55 mm 处）。3× 以上定点抖动虽然不到 0.8°，来回跳读时相位却散到 19–103°，不能用。光驱振动大，要先固定 | SydneyOwl，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20799844) |
| ASUS SDRW-08U9M-U | USB / Windows | RITEK ARITA DVD-R，随机数据 | `fua` | CAV，2355 rpm | 0.79–1.08°（56–76 µs） | 和同一张盘在 DS8A8SH 上的 5 个相位差 −0.23、+0.25、−0.67、−0.05、−0.04°。`geo` 见上表 Fachep 的 DVD+R。DVD-RW 上 `--speed 2770` 约 1432 rpm，抖动 0.69°，能响应降速（bczhc 的报告）。 | bczhc，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| HP BD-RE BU20N（LG OEM，0403） | USB / Windows，用 WindowsNoEditor 自己的探测程序 | 联想 Thinkplus CD-R 80 min | 每次先读远处，READ CD 单扇区 | CAV，1241 rpm（`0x0583`）、2482 rpm（`0x0B06`） | 1241 rpm 约 0.45°（约 60 µs），2482 rpm 约 1.3–3.0° | 不是用本工具测的，方法相同；在扇区约 65,600 处测到沿轨道约 +0.2 mm 的接缝 | WindowsNoEditor，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| Sony Optiarc AD-7201S（1H9K） | Windows | Memorex CD-R（ATIP 97:15:17），随机数据 | `fua` | CAV，2168 rpm（`--speed 2822`） | 0.61–0.68°（47–53 µs） | `geo` 36 级跑通，恒定轨距 rms 0.51°，二次 0.35°，有几个点偏离较大，原因未查。沿轨道常数还没测。`geo` 后再用 DIS 图像法精修，成功出图（之前试约 15 张未成）。读 DVD-R（`CMC MAG. AM3`）时约 7514 rpm，请求 4x 或 2x 都不降速（2x 时 7514 rpm），抖动 1.7–2.1°，内圈更差，恒定轨距 rms 0.51°，二次 0.41° | pugod124，[disc-probe #2](https://github.com/Ashley-QwQ/disc-probe/issues/2) |
| Slimtype DVD A DS8A9SH（EA16） | Windows | CD-R（ATIP 97:15:17） | `fua` | CAV，约 2033 rpm | 2.9–3.4°（238–275 µs） | `geo` 36 级跑通，chi2/dof 2.75，后面有些点偏 1–2°，恒定轨距不够或抖动造成，未分开。两张盘就校准成功（用户反馈，无量化图像误差） | kasumikira，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19415813) |
| HL-DT-ST SP80NB80（RC00） | USB / Windows | DVD-R（同一张盘在 HP 上读到 MID `CMC MAG. AM3`） | `fua`（约 200 ms，8 圈） | CAV，2355 rpm | 约 236–1714 µs（3–24°） | 噪声太大，`geo` 在第二级停下。`--speed 3324` 也不降速，噪声更大（723–3368 µs），不适合 | Sliicy，[disc-probe #1](https://github.com/Ashley-QwQ/disc-probe/issues/1) |
| HP HLDS GUD0N（SD03） | 内置 / Windows | DVD-R（MID `CMC MAG. AM3`） | `flush` | 默认转速不稳定（混合、CLV）；`--speed 3324` 为 CAV，2401 rpm | 3.0–3.3°（206–228 µs），2401 rpm 下 | 最新版 `geo` 22 级跑完，但 rms 3.7°，chi2/dof 9.4，单点偏差最大约 8°，结果不可信 | Sliicy，[disc-probe #1](https://github.com/Ashley-QwQ/disc-probe/issues/1) |
| HL-DT-ST GP57EB40 | Windows | DVD-R（MID `CMC MAG. AM3`），随机数据 | `fua` | CAV，2355 rpm | 0.11–0.16°（7.5–11 µs） | 抖动是目前报告里最低的。`geo` 22 级跑通，恒定轨距 rms 0.78°，二次 0.53°，有三个点噪声偏大。u、v 和 li-yifei 用 GP90NB70 测的同款盘几乎相同（179792.143 对 179792.142，5.5374125 对 5.5374129）。导出预设的转换误差最大 0.366°，rms 0.086°。用预设经 DIS 刻图成功，[照片](https://github.com/Ashley-QwQ/disc-probe/issues/1#issuecomment-6672481372)里图案清晰，轮廓和设计一致（用户反馈，无量化图像误差） | MasterMT9，[disc-probe #1](https://github.com/Ashley-QwQ/disc-probe/issues/1) |
| PLDS DVD±RW DU-8A5LH | Windows，用 WindowsNoEditor 自己的探测程序 | 海存 POSO CD-R 80 min（ATIP 97:27:18） | 每次先读远处，READ CD | CAV，2032 rpm（`0x06E4`）；`0x0583` 下转速不恒定 | 每级 σ 中位数 0.47° | 阶梯残差 rms 0.73°。和 BU20N 测同一张盘，几何一致，只差一个约 25 帧的沿轨道常数。这台光驱读盘时，有些扇区的完成时刻固定偏开约 0.5°，同一张盘拿回 HP 上读就没有，所以是它读盘的问题，不是盘的问题：整盘校准没问题，测局部细节不适合。 | WindowsNoEditor，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| ASUS DRW-24D5MT（1.00） | Windows | DVD+R（MID `MCC/004/0`），随机数据 | `fua` | CAV：`--speed 5540` 2353 rpm，默认和 `--speed 11080` 4747 rpm | 2353 rpm 下 0.49–0.55°（35–39 µs），4747 rpm 下 0.78–0.98° | 两档相位差 0.4° 以内。`geo` 22 级跑通，恒定轨距 rms 0.29°，χ²/dof 2.35 | Disappear9，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| ASUS SDRW-08D2S-U | USB / Windows | Verbatim CD-R | `fua`（2 圈，57.4 ms） | `--speed 1411` 是 CLV 约 4x；`--speed 4234` 是 CAV，2090 rpm | 0.19–0.28°（15–23 µs），2090 rpm 下 | `geo` 36 级跑通（`--media cd --speed 4234`），恒定轨距 rms 0.485°。`disexport` 的预设经 `disc-presets.json` 导入 DIS，不做精细标定，同一台光驱以最低速刻图成功，图案轮廓和原图一致（[照片](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19424471)，用户反馈，无量化图像误差）。这张盘很薄、接近透明，要避开镜面反射的打光才看得清 | moodyos，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| 联想 Ultraslim DVD（MD00） | USB / Windows | 铼德水蓝 CD-R（ATIP 97:24:01） | 数据轨 `fua`，音轨先读远处 | CAV，约 2090 rpm（`--speed 1411`） | 数据轨内 / 中 / 外圈 0.56 / 0.47 / 0.35° | `geo` 数据轨 rms 0.14–0.15°，音轨 0.096°，都是 36 级。数据轨第一次首尾检查没过（`changed`），原盘重测通过。两种测法导出的 DIS 参数相差约 109 帧的沿轨道平移，和十字线照片上约 22° 的扭转对得上。READ CD 的读偏移没有单独测 | lh321325，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20791605) |
| ASUS SDRW-08D2S-U（B911） | USB / Linux（bczhc 的移植版） | Verbatim DVD+R（内圈编码 `ZE0460-DVR-T47D`） | 未报告 | 未报告 | 未报告 | `geo` 加网格扫描修正后导出预设，转换误差最大 0.118°，用它刻图成功（用户反馈，无量化图像误差）；另一份 Verbatim 预设对这张盘无效。预设和照片见 [DiscImageStudio #140](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/140) | NO-ob，[disc-probe #6](https://github.com/Ashley-QwQ/disc-probe/issues/6) |
| PLDS DVD-RW DU8A6SH | macOS（[discprobe-macos](https://github.com/NaiveTomcat/discprobe-macos)） | 绿联 DVD+R（MID `MCC 004`，内圈 `PR25014-P16`），随机数据 | `fua` | CAV，1796 rpm（`--speed 4155`；2x 和 3x 是同一档，4x 下 `geo` 中止） | 约 0.68–0.83° | `geo` 22 级跑通，rms 1.45°；51.4–52.8 mm 有一段噪声带，不完全复现，去掉后 0.21°，u、v 几乎不变。和 zhajial 对同款盘的 DIS 照片标定（[DiscImageStudio #132](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/132)）相差约 0.15° rms。导出 ISO 用系统刻录（3x）出图正确，DIS 流式刻录选 2x 时出错，原因未查 | ShiroiTree，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107) |
| PIONEER DVD-RW DVR-S21（PA01） | Windows，接口未报告 | DVD-R，标识 Verbatim、外包装 SOKCK，用户认为可能是假冒盘，真伪不明（MID `MCC 03RG20`，内圈 `111102-S1`），随机数据 | `fua` | CAV，约 4747 rpm（`--speed 22160`，16x） | 0.54–0.70°（19–25 µs） | `geo` 22 级跑通，恒定轨距 rms 0.188°，chi2/dof 0.97。同一张图用 `image` 生成的 ISO 和 DIS（16x CAV，直接填 disc-probe 的预设）各刻一张，都没有可见偏差，DIS 那张可能略有缩放（用户反馈，无量化图像误差）。此前 DIS 粗标和边界各三次，精细标定没有出线 RiDATA（和 UJ272 那行同一盒）直接用 domerawind 的预设，16x 刻标线，又竖又直（用户反馈）。DIS 1.4.1、1.4.2 在 UJ272 和这台上封盘都报失败，但图像完整，当时预设里的扇区数是 2298496，比空白盘可写的多（同款 RITEKF1 空盘在 GH70N 上 `info` 报 2297888）。UJ272 换成 2295104 后封盘正常，这台还没有重刻的结果。[DIS #183](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/183#issuecomment-6691519009) 查明多出的 608 扇区是收尾要用的边界开销（TBO 592 加 BSGA 16），`RITEKF1` 上按 2297888 重新拟合的预设[封盘正常](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/183#issuecomment-6690200194)（UJ272 那行的报告）。 `--speed 5540` 能降到约 2354 rpm。 | Lakida0，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19434982) |
| HL-DT-ST SP80NB80（RC00） | Windows | Verbatim DVD-R AZO 95101 2201-203（MID `MCC 03RG20`），随机数据 | `fua` | 约 1432 rpm（`--speed 3324`） | 未报告 | `geo` 跑通，恒定轨距 rms 0.43°，chi2/dof 4.79，二次轨距 0.33°、2.95。再用 DIS 精细标定，一共刻了 5 张盘后图案对上了（用户反馈，无量化图像误差）。读 `CMC MAG. AM3` 时同一台光驱噪声太大，见上一条记录 | Sliicy，[DIS #171](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/171) |
| HL-DT-ST BD-RE WH14NS40（1.02） | SATA / Windows | Verbatim DVD-R AZO 95101 2201-203，随机数据 | `fua` | 重新放盘后 CAV，约 9280 rpm；`--speed 1411`、`3324`、`5540` 都是 CLV，之后不加 `--speed` 也还是 CLV，重新放盘才恢复 | 0.22–0.49°（3.9–8.9 µs） | `geo --speed keep` 用 2:35 测完 22 个点，覆盖 25.7–54.2 mm，rms 0.29°，chi2/dof 2.41，不确定度 0.20°；加二次螺距修正后 rms 0.14°。光驱在第 4 个点降到约 5913 rpm 并保持，没有读取失败，结果也看不出偏移。还没刻过盘。默认的 5540 kB/s 会让它进入 CLV（约 3178 rpm），`geo` 只拿到 6 个不能用的点 | sanitysama，[#171](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/issues/171#issuecomment-6711804614) |
| HL-DT-ST GHB0N（JE01） | SATA / Linux（bczhc 的移植版） | Banana 蓝色 DVD-R GSD-B-401（MID `MCC 03RG20`，内圈 `111102-S1`），随机数据 | `fua` | CAV，2361 rpm（`--speed 5540`） | 0.54–0.56°（38–39 µs） | `geo` 跑通，恒定轨距 rms 0.176°，chi2/dof 0.90。和 Lakida0 用先锋 DVR-S21 测的同 MID、同内圈编码的盘相差约 0.05° rms（峰峰 0.17°）。用户看到细微曲折后手调参数，刻出的径向线更直（目测）；手调结果和 `geo` 相差约 0.08° rms，小于测量不确定度 | dhao2001，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19438546) |
| HL-DT-ST GU70N（LS20） | USB 转 SATA，外加 12V 供电 / Windows 11 | 换过标签的 Ritek DVD+R（MID `RITEK/F16/1`，内圈 `VR5F16-01294`），随机数据 | `fua` | CAV，约 2293 rpm（不加 `--speed` 和默认 `geo` 相同） | 0.58–0.85°（42–62 µs） | `geo` 22 级跑通，25.7–54.3 mm，rms 0.22°，chi2/dof 1.15，不确定度 0.16°。预设导入 DIS 后刻图成功，DIS 用 4x | LTVA1，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19461627) |
| TSSTcorp CDDVDW SN-208FB（CH00） | Windows，接口未报告 | 铼德 e 时代 DVD-R（MID `RITEKF1`，PW104），用另一台光驱写的随机数据 | `fua` | CAV，约 2351 rpm（`--speed 5540`） | 0.48–0.58° | `geo` 22 级跑通，rms 0.097°，chi2/dof 0.27；请求 8x 时 0.129°、0.49，两次相差约 0.03° rms。和本仓库 GH70N 的 Ritek F1 相差约 0.05° rms（峰峰 0.17°）。同一种盘刻普通数据多次成功，最高 8x（用户反馈），但刻图案失败：RITEKF1 用 DIS 流式和 ISO 刻了四张，约 0.3 MB 处失败；RiDATA 4x 约 284 MiB、另一种 DVD 4x 约 270 MB 处失败（`0xC0AA0301`）。其中 RiDATA 和那种 DVD 在先锋上能刻 | Lakida0，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19435910) |
| HL-DT-ST BD-RE BU40N（1.05） | Linux，SG_IO（不用 root） | Verbatim 4.7 GB 16x DVD+R（MID `MCC/004/0`，2295104 扇区） | 未报告 | CAV，2380 rpm（`--speed 5540`）；默认速度噪声大 | 约 0.12°（5.5 µs） | `geo` 可读范围 25.64–54.255 mm，恒定轨距 rms 0.329°，chi2/dof 3.14，检查点漂移最多 −0.175°。`tools/geo_polyfit.py` 二次修正（峰峰 1.32°）后 `disexport`，测量范围内和实测最多差 0.004°，外推到 24–58 mm 最多差 1.24°。预设直接用 DIS 1.6.0 Linux CLI 出图，growisofs 默认速度（约 5–8x）刻：十字线扫描四臂弯曲 −0.9°、+0.4°、+0.5°、−1.9°，没有约 116° 的一个 ECC 块扭转；照片也对。之前按教科书值（24/58 mm、恒定轨距）刻的盘看不出图 | AmmarkoV，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-19864687) |
| LG BH10LS30 | Windows，接口未报告 | Ritek BD-R 12x；Ritek DVD+R 16x | 未报告 | CAV（4x） | 未报告 | BD-R 上 `geo` 和 `disexport` 跑通，用预设在 DIS 刻精细标定图：8x 时 DIS 刻录失败（盘没写坏），同一张盘 4x 刻成，标定线和直线对得上（用户反馈，无量化图像误差）。`--split` 测量镜像和 RayInk 生成的镜像 8x 都能刻。DVD+R 4x CAV 标定精度相同 | LTVA1，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20157099) |
| hp DVDWBD TS-LB23L（0600） | USB / Windows 11 | RITEKF1 DVD-R，4x IMAPI 刻的随机数据（2295104 扇区） | `plain`（普通读和 FUA 都约两圈，FUA 没有收益） | CAV：默认约 3600 rpm，`--speed 5540` 约 2380 rpm。光驱自报 `pure_cav=false`，实测内外周期比 1.00002–1.0049 | 相位 0.12–0.41°（8–23 µs）；区间周期 3.8–8.9°，被偶发 144–185 ms 的慢读拉高 | `geo` 25 级，24.49–57.71 mm，三次轨距 rms 0.084°，chi2/dof 0.20，不确定度 0.121°，轨距几乎恒定；检查点复读漂移不超过 0.047°。预设（2297888 扇区）刻了网格盘和成品图，目视径向线基本直。区间周期抖动大，但相位和 `geo` 都正常，不能只凭它判光驱不能用 | Baizinico，[#107](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio/discussions/107#discussioncomment-20264365) |
| Lite-On iHAS122（ZL0C） | Linux Lite 7.6（内核 6.8） | Verbatim DVD+RW（`MKM/A02/0`）；Maxell DVD-R（`CMC MAG. AM3`）；Maxell CD-RW（ATIP 97:10:00） | 未报告 | DVD：`--speed 11080`（约 4750 rpm）和 22160 是 CAV，更低的档是 CLV。CD-RW：1411（8x）是 CLV，2822（3438 rpm）和 4234 是 CAV | DVD+RW 0.6–0.7°；AM3 0.35–0.8°；CD-RW 0.25–0.76° | `geo` 都用 CAV 档：DVD+RW 24.49–57.56 mm，rms 0.47°，chi2/dof 5.8，轨距修正后 0.10°；AM3 24.49–57.47 mm，rms 0.53°，chi2/dof 6.6，修正后 0.19°；CD-RW 25.68–57.61 mm，rms 0.45°，修正后 0.18°，但 38.98–39.57 和 49.38–49.85 mm 两条带每次都测不到（两张盘、各种速度、重新生成随机数据都一样），插值跨过后图上看不出。DVD 用 growisofs、CD 用 cdrdao（Mode 2 Form 1 toc）刻 | nikolavel04，[disc-probe #67](https://github.com/Ashley-QwQ/disc-probe/issues/67) |

</details>

Linux 支持最初由 bczhc 移植（[bczhc/disc-probe](https://github.com/bczhc/disc-probe)），现已合入本仓库。macOS 版由 NaiveTomcat 移植：[NaiveTomcat/discprobe-macos](https://github.com/NaiveTomcat/discprobe-macos)（GPL-3.0-or-later），发布包里带签名、公证过的通用 helper，不需要编译。

</details>

## 手动使用

<details>
<summary>新手教程、下一步提示、盘符、结果路径、常用参数、Tab 补全、语言、小游戏和本地文件</summary>

这些提示、进度和动画只在标准输出是终端时出现。管道、重定向和脚本调用得到的输出基本和以前一样，结果文件的格式也没变。在终端里想关掉它们，设 `DISCPROBE_PLAIN=1`。

- 新手教程：第一次运行 `guide` 时会问要不要看，回车或 `y` 看，`n` 跳过，只问一次；已经有真实测量结果的不会问。`python -m discprobe tutorial` 随时可以再看。
- 引导控制台：`python -m discprobe menu` 打开全屏步骤界面，不带参数运行 `python -m discprobe` 也是它。打开时先播放和 `guide` 一样的光盘动画，命令运行时的进度动画和等待小游戏也没有改动。上下键选步骤，Enter 看详情，`r` 运行，`e` 改命令行，`c` 复制，`:` 搜索全部命令，`?` 看按键；图片步骤是一个表单，可以把图片拖进窗口，Tab 补全路径。它只用 Python 自带的功能，没有新依赖；终端不支持按键时退回编号菜单，管道和 `DISCPROBE_PLAIN=1` 下只打印文字步骤。
- 下一步跑什么：`guide` 列出做过的步骤并打印下一条命令，不碰光驱。不带参数运行 `python -m discprobe` 会打开引导控制台（`menu`）；在管道和脚本里仍是原来的提示输出。有了图片镜像后，它还会讲怎么看盘和看到不同结果该怎么办。`info`、`timing`、`geo`、`random`、`image`、`disexport` 跑完也会打印下一步，`timing`、`geo`、`random`、`image` 还会在前面列出进度。`timing` 还会给判定：不是 CAV 就换速度，抖动大于约 2° 建议换个速度，大于约 5° 说明这台光驱很可能不适合（这两个门槛来自实践报告表，不是严格界限）。
- 盘符：`list` 列出光驱。在终端里可以不写 `--drive`，只有一台就直接用，有多台就问你。
- 结果路径：`--geo` 还接受结果文件夹、`latest` 和 `pick`（手动选）。`results --pick` 按盘和光驱分组，再按精度或日期排序。`latest` 会跳过模拟驱动器的结果和中途停下的结果。如果更新的测量没做完角度修正或没通过检查，`--geo latest` 会停下来，提示你重测或指定结果文件夹。现在的结果会标明自己提前停止了；之前版本留下的结果只能按少于 8 级或 χ²/dof 超过 25 判断，8 级以上中途停下的分辨不出来。`results geo` 列出做过的测量，`results geo --latest` 只打印一行路径，方便写脚本。
- `--sectors` 有三个意思：`timing`、`geo` 里是每次读几个扇区，`16` 读一个完整的 DVD ECC 块；`random` 里是刻多少；`disexport` 里是盘的容量，DiscImageStudio 里也填同一个数。`info` 会打印建议值和来源，以空白盘上的为准。
- `--speed` 可以写 kB/s，也可以写倍速，如 `4x`（按 `--media` 的 1x 换算）。DVD：`2.4x` = 3324，`4x` = 5540（`geo` 默认），`8x` = 11080。CD：`8x` = 1411（默认），`16x` = 2822，`24x` = 4234。低速通常噪声更小，但不是每台光驱都会换档，要看 `timing` 打印的转速。
- `--ranges` 接受扇区范围 `a-b,c-d`，默认的已刻录区 1–98% 适合大多数盘。`geo` 总在同一处停下，或者外圈有换速跳变时，把那段排除。最后一个扇区看 `info`。
- CD 和 DVD：步骤相同，每条命令加 `--media cd`。终端里如果盘是 CD、命令却是 DVD 设置，会先问要不要加；托盘是空的也会直接说。
- 中途出事：测量时开仓、盘被取出或换过，`timing` 和 `geo` 会立刻停下并说明原因，退出码 1。已测的部分会保留并标明提前停止，`--geo latest` 不会用它。写镜像被中断时，没写完的文件会被删除；如果是关窗口这种来不及清理的情况，`guide` 也不会把它当成写好了。
- Tab 补全：`python -m discprobe completion install` 支持 PowerShell、bash 和 zsh。它在主目录写一个脚本，并在 shell 的启动文件里加一行，`completion uninstall` 会把两者都删掉。当前窗口要新开或运行它打印的那一行才生效。在 PowerShell 上，`discprobe` 这一行按 Tab 会弹出列表，其他命令的 Tab 不变。按 Tab 不启动 Python，所以更新后要再装一次。
- 语言：在终端里跟随系统语言。用 `--lang zh`、`--lang en` 或 `DISCPROBE_LANG=zh` 指定。管道、重定向和 `DISCPROBE_PLAIN=1` 始终是英文，只有命令里写了 `--lang` 才变。结果文件不翻译。
- 进度：`timing`、`geo` 和写 ISO 时显示同样的状态行。窗口窄时依次省掉部分内容，不会折行。按 Ctrl+C 会保留已测的部分并说明位置。在 Windows Terminal 等支持的终端里，标签页和任务栏按钮也会显示进度。宽窗口里 `timing`、`geo` 的进度行还有最近 12 次读取耗时的小图。
- 数据行：在终端里，`timing` 的 Zone 和 Target 行按列对齐。管道和脚本拿到的还是原来的字节。
- 小游戏：测量时按 `g` 打开，`n` 换下一款，`q` 关闭。贪吃蛇：方向键或 WASD 转向，`r` 再来一局。刻满：方块从右边飞进来往左堆，上下移动，右键旋转，左键快落，排满一列就消掉。合并扇区：方向键滑动，相同的块合并翻倍（`2K`、`4K`……），棋盘留到下次等待接着玩。数独：方向键移动，数字键填，`0` 或空格清除；打开时估计还剩 30 秒到 2 分钟是 4×4，2 分钟以上是 6×6（2×3 宫），不足 30 秒不提供。测量输出照常打印在它上方。不按 `g` 就没有这些，管道、`DISCPROBE_PLAIN=1` 和 `--no-animation` 下也不会出现。
- 本地文件：除了 `results` 和生成的镜像，程序只在 `%LOCALAPPDATA%\disc-probe\`（其他系统是 `~/.local/state/disc-probe/`）写两个小文件：`games.json` 存合并扇区的棋盘，只在进度行关闭时写；`tutorial_offered` 记录问过教程。Tab 补全另外写的文件见上面。这些都可以直接删除。

进度行和小游戏都没有后台线程，因为后台线程可能拖后完成时间戳。它们在主线程里，趁每次计时读之前的随机等待来画，花掉的时间从等待里扣。在模拟驱动器上，相同种子下加不加这些、玩不玩四款游戏，`summary` 和事件逐条相同。动画每秒最多 8 帧，和之前的进度行一样，但带颜色时每帧写的字节更多。`timing` 比较过旧进度行：有无它的差别（0.01–0.20°）和重复测量的差别（0.02–0.23°）相同。新动画、小游戏和 `geo` 还没在真实光驱上比较过，介意的话加 `--no-animation`，或者用管道跑，重要的测量也别玩游戏。

`timing` 和 `geo` 测量时会把进程调到高优先级。2026-11-06 之前这一步在 64 位 Python 上一直失败，所以之前用 64 位 Python 跑的真实测量都是普通优先级，上面的比较也是。实践报告表里用这个工具在 Windows 上测的数据多半也是，移植版和别的探针不一定。高优先级对抖动的影响还没有比较过。Linux 上用 `SCHED_FIFO` 实时调度并绑定一个 CPU，失败时退回 `nice -20`。

Windows Terminal、Ghostty、WezTerm、kitty 和 Claude 桌面应用的终端会自己绘制方块字符，所以在这些终端里自动用线条进度条和半块像素的开屏光盘（需要 UTF-8）。其他终端默认全用 7 位 ASCII，不受代码页和字体影响，比如 Windows 自带的旧控制台窗口；`DISCPROBE_UNICODE=1` 可以手动换成更细的图形。`NO_COLOR` 只关颜色；`--no-animation`、`DISCPROBE_NO_ANIMATION=1` 和 `CI` 关动画。转动的小光盘只是装饰，不代表实际转速。详见[手册](docs/MANUAL.md#手动使用)。

</details>

## 另一种用法：计时加图像法精修

计时结果不够完美时，也可以只用它把参数带到足够接近，再用 DiscImageStudio 的图像法精修。pugod124 之前试了约 15 张 CD 都刻不好，这样做之后成功出图，详见 [disc-probe #2](https://github.com/Ashley-QwQ/disc-probe/issues/2#issuecomment-6650565706)。

<img src="docs/showcase/pugod124_cd.jpg" width="60%" alt="pugod124 的 CD-R：先用 geo，再用 DiscImageStudio 精修后刻出的图案">

*pugod124 用这种方法刻的 Memorex CD-R，已裁到盘面。*

## 局限

同一个 MID 的盘几何也可能不同：两张 `CMC MAG. AM3` 的轨距差约 0.7%。所以别人的预设不一定能用，要量自己这批。

光驱之间差别很大。转速不是 CAV，或者抖动太大（比如 200 µs）的光驱，测出的几何可能不能用，先跑 `timing` 看结果。

高转速读外圈可能出现假象。GH70N 在 3226 rpm 读 CD 时，49.8 mm 以外的完成时刻会晚约 0.2 ms，会被误读成几何，降速后就消失了。

我们自己刻图只在 GH70N 上做过，其他光驱的结果来自计时对比和少数用户的刻盘。

数据 CD 的沿轨偏移可以拍标靶盘来测，也可以用网格盘测。206 帧只对 GH70N 加 IMAPI 刻录、READ(12) 读取这条路径成立。CMC CD-R 在约 33 mm 处还有约 0.4° 的落差，可能是刻录时的接缝，正在核对。

`geo` 对 DVD 和 CD 走角度梯子；蓝光常被光驱以恒定线速度（CLV）读取，`geo --media bd --bd-zones 25` 会改量转一圈的时间。这样只能得到半径，角度可能差 100 圈以上，不能直接刻图；先把 `--speed` 提到 17980（4x）试试，读成恒定转速（CAV）后再用 `disexport` 写成 DiscImageStudio 的蓝光预设。

**蓝光这条路线是实验性的：它给的是螺旋的「形状」，不是「尺度」。** 计时能把曲率、容量、线速度测准，但轨距仍是 0.3200 µm 的先验，内径又挂着一个拟合看不见的计时偏置（1.43 µm/µs），所以最后那个比例必须靠一张校准盘从盘上定下来，**不能直接拿计时预设去刻图案**。实测过一次：同一张 BD-R，计时预设与 burn-verified 预设的半径在盘缘只差 4 µm，角度却差 106 圈，刻出来是十几条臂的螺旋。局限、三条判据与实测表见[使用手册](docs/MANUAL.md)与 [`docs/research/BD_CLV_GEOMETRY_SOLVER.md`](docs/research/BD_CLV_GEOMETRY_SOLVER.md)。

## 安全

测量路径只放行 [SCSI 白名单](discprobe/scsi.py) 中的命令，包括调整读取速度。刻录和擦除有独立的写盘路径。运行 `burn` 需要明确给出 `--yes-write`，网页上需先确认刻录。Linux 所需刻录工具见[安装说明](INSTALL-linux.md)。

## 文档

| 文档 | 内容 |
|---|---|
| [自动标定图解与推导](docs/AUTO_CALIBRATION_EXPLAINED.md) | 从读取时间到盘面角度：周期、整圈消歧、几何拟合与选点，以及数学证明的条件和实盘证据 |
| [两阶段标定原理](docs/algorithm/zh/overview.md) | 怎么用读取计时测螺旋、用照片校准偏移，以及哪些修正会用在成品上 |
| [使用手册](docs/MANUAL.md) | 每个命令的原理、参数、输出和自检结果，包括辐条盘、纹理环盘、多假设标定盘和 CD |
| [知识汇总](docs/KNOWLEDGE.md) | 方法原理、硬件实测、踩过的坑和结论 |
| [CD 物理模型](docs/CD_PHYSICAL_MODEL.md) | CD 的实现和时序假设 |
| [作品照片](docs/showcase/README.md) | 每张照片对应的盘和刻录方式 |
| [`evidence/`](evidence/README.md) | 原始测量数据和图，可复现 |
| [dis-cd-timing](https://github.com/WindowsNoEditor/disc-probe/tree/dis-cd-timing/contrib/dis-cd-timing) | WindowsNoEditor 的 C# 探测程序、拟合脚本和原始数据（在他们的 fork 里） |

想做彩色 DVD，见[彩色 DVD 刻图](docs/colour.zh.md)。指南末尾附有给 agent 的检查清单。

## 前人工作与致谢

用读取计时测扇区角度，并不是这里首创：

- 光盘防拷里的 DPM（Data Position Measurement），SecuROM 4 及以后的版本都在用；
- redump 论坛 2025 年讨论过用 FUA 反复重读同一扇区来测一整圈的时间；
- 飞利浦专利 US7538787B2《在光盘上写入标签的方法》（优先权 2002 年，2017 年失效）已经描述了同样的思路用于在数据区刻可见标签：记录 ECC 块读完的时间戳、用重复读取求转动周期、跳跃距离逐轮加倍。

本仓库做的是：在普通消费级光驱上可复现的开源实现，处理实机的各种问题，用协方差驱动的逐级测量加不确定度估计，做实盘网格验证和跨盘修正，并能导出 DiscImageStudio 预设。

其中实验性 BD/CD 几何计算的部分算法与实现，以及 `--install` 安装功能，由 domerawind 与 DeepSeek-v41F 共同完成；相关 PR 见仓库历史，便于追踪代码来源。

感谢 WindowsNoEditor 在 PR #29 中为 `geo` 贡献中位数剪切和离线重放工具。

数据面刻图的编码参考了 [DiscImageStudio](https://github.com/JiaFeiMiao-K-Cat/DiscImageStudio)，`discprobe/efmplus.py` 移植自它。感谢 NaiveTomcat 和 bczhc 的移植，也感谢报告实测结果的 anyezhixie、bczhc、Disappear9、domerawind、FanJZSS、kasumikira、Lakida0、li-yifei、MasterMT9、moodyos、NaiveTomcat、NO-ob、pugod124、ShiroiTree、Sliicy、WindowsNoEditor 和 zhajial。

## 许可

Copyright (C) 2026 Ashley-QwQ

可选的 DVD 灯下布景改写自 Discratcher 的盘面渲染器，Copyright (C) 2026 Yigu Wang，按 GPL-3.0-or-later 发布。来源和改写范围见 [NOTICE](NOTICE)。

本程序是自由软件：你可以按照自由软件基金会发布的 GNU 通用公共许可证（第 3 版，或任何更新的版本）重新发布和修改它。发布本程序是希望它有用，但不提供任何担保，包括适销性或特定用途适用性的隐含担保。详见 [LICENSE](LICENSE)。SPDX：`GPL-3.0-or-later`。

用 `python -m discprobe simulate --picture my_picture.png --sheet sheet.png` 在 CPU 上预测盘面外观；这是模型，不是照片。
