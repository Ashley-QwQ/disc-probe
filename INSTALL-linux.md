# Linux 启动与安装

## 完整包

只用 Linux x86_64 选 `disc-probe-<版本>-linux-x86_64.zip`（<!-- size:linux-x86_64 -->约 165 MB<!-- /size -->），只用 Windows x86_64 选 `disc-probe-<版本>-win64.zip`（<!-- size:win64 -->约 120 MB<!-- /size -->）。
两个平台都用或不确定时选 `disc-probe-<版本>-full.zip`（<!-- size:full -->约 270 MB<!-- /size -->）。各包自带便携 Python 3.13 及依赖。Linux 需要 glibc 2.28 或更新。先用发布页的 SHA256SUMS.txt 核对 ZIP，
再在可写目录里用 `unzip` 解压并启动：

```sh
unzip disc-probe-<版本>-linux-x86_64.zip
cd disc-probe-*-linux-x86_64/
bash start-linux.sh
```

没有 `unzip` 时，先安装它，或把第一行的 `unzip` 换成 `busybox unzip`。不要用 `python3 -m zipfile` 解压：它会丢掉执行权限，启动时会报“找不到可运行的包内 Python”。已经这样解压的，删掉解出的文件夹重新解压。

启动器优先在 GTK 原生窗口打开大厅，关窗后任务继续。再次运行同一条命令可回到作品。缺少窗口依赖时自动打开浏览器。

没有图形桌面时，窗口和浏览器都不会打开（终端仍会显示“正在打开浏览器”，不用管）。终端第一行是带令牌的地址，可以在别的电脑上打开：

- **同一局域网**：把地址里的 `127.0.0.1` 换成这台 Linux 的局域网 IP，端口和令牌照抄。启动时不要加 `--local-only`。
- **只能用 SSH 连上**：在你的电脑上运行下面的命令并保持连接，再原样打开终端打印的地址。地址里的端口不是 8765 时，把两处 8765 都换成那个端口。

```sh
ssh -L 8765:127.0.0.1:8765 用户名@Linux主机
```

你的电脑上 8765 已被占用时，先停止 Linux 上的服务，再用 `bash start-linux.sh --port 8799` 换个端口启动。

Debian / Ubuntu 的原生窗口使用系统 Python 3.11+。安装 `python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-webkit2-4.1 python3-venv`，再为窗口准备可以读系统 GI 的环境：

```sh
python3 -m venv --system-site-packages ~/.venvs/disc-probe-window
~/.venvs/disc-probe-window/bin/python -m pip install pywebview==6.2.1
DISC_PROBE_WINDOW_PYTHON=~/.venvs/disc-probe-window/bin/python bash start-linux.sh
```

核心继续用包内 Python。系统 `python3` 已具备这些依赖时可直接运行启动脚本。灯光预览在内核无 WebGPU 时选用 CPU。

在大厅点“退出”，或在包目录运行 `./linux/python/bin/python3 -m discprobe webui stop` 停止服务。
浏览器模式只用包内 Python。
在 Windows 上解压 win64 或 full 后，双击 `Start (Windows).bat` 即可启动。

## 通用 wheel 或源码

这些安装方式需要 Python 3.11 或更新版本。离线使用时，提前准备与架构、
Python ABI 和 glibc 兼容的 NumPy、Pillow、SciPy 和 headless OpenCV wheel。
下面以 `1.0.1` 的 wheel 为例。使用其他发布版本时，把命令中的 wheel 文件名换成下载的实际名称。

把发行 wheel 和匹配的依赖 wheel 放进 `wheelhouse/`，可离线安装：

```sh
pipx install --pip-args='--no-index --find-links=wheelhouse' ./disc_probe-1.0.1-py3-none-any.whl
```

也可以用全新虚拟环境（系统需要提供 `python3-venv`）：

```sh
python3 -m venv dp-venv
dp-venv/bin/python -m pip install --no-index --find-links=wheelhouse ./disc_probe-1.0.1-py3-none-any.whl
dp-venv/bin/disc-probe version --json
dp-venv/bin/disc-probe selftest
```

本机离线做图时启动网页服务，再打开服务打印的地址。服务在前台运行。用完点大厅的「退出」，也可在另一个终端从同一目录运行 `dp-venv/bin/disc-probe webui stop`。

```sh
dp-venv/bin/disc-probe webui --local-only --no-drives
```

从源码 tar.gz 安装时，解包后把 pip install 命令中的 wheel 路径换成解包后的源码目录。
构建后端仅使用 Python 标准库，不需要联网获取构建依赖。依赖 wheel
需提前备好，`pipx` 本身也需预先安装；发行包并未发布到 PyPI。

若 Ubuntu 缺少 ensurepip，又不能联网装 `python3.12-venv`，可由已有的
pip（22.3 或更新版）仅充当安装器，目标仍是全新隔离环境。把 `~/old-venv` 换成你已有的、带 pip 的虚拟环境：

```sh
python3 -m venv --without-pip dp-new-venv
~/old-venv/bin/python -m pip --python dp-new-venv install --no-index --find-links=wheelhouse ./disc_probe-1.0.1-py3-none-any.whl
```

上例不会把 `~/old-venv` 里的 NumPy 等已安装依赖复用到新环境，仍需全部依赖 wheel。

网页、设计和自检无需光驱。光盘测量和写入需要另行安装发行版提供的工具：

| 介质／用途 | 外部工具 |
| --- | --- |
| DVD 内置写入；BD 的外部手动写入 | `growisofs`（通常来自 `dvd+rw-tools`） |
| DVD / BD 介质检查 | `dvd+rw-mediainfo`（同一工具包） |
| CD DAO 写入 | `cdrdao`，使用程序生成的 TOC，保持预扰码所用的 Mode 1 / Mode 2 布局 |
| CD 介质和速度检查 | `wodim`（内置 CD 路径也需要它，不能只装 `cdrdao`） |

当前内置 `burn` 只接受 DVD / CD；BD 需走生成镜像后的外部刻录步骤，
我们自己的 Linux 机器没有光驱，没测过实盘，也没从界面里刻过盘。已有用户在 Linux 上测盘并刻图成功，见 [README 的实践报告表](README.md#有实践报告的光驱)。
Linux 用户需有 `/dev/sr*` 的读写权限，通常加入 `cdrom` 组后重新登录：

```sh
sudo usermod -aG cdrom "$USER"
```

若 `/dev/sr*` 被独占，程序会回退到对应的 `/dev/sgN`，该设备也需要读写权限。
以普通用户运行网页服务。Windows 内置 CD DAO 尚未实现，
可使用 Linux 的 `cdrdao` 路径。上表中的刻录工具需另外安装。
