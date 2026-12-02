# 手机拍照页走查与修正

基点 `a58ee13`，分支 `codex/phone-walk-1201`。使用 chrome-headless-shell 模拟 390×844 触屏手机和 Android 移动 UA，中文、英文各走一遍。另走查英文 360×640 竖屏及 844×390 横屏。

手机打开的是服务通过 `/api/phone-link` 签发的链接，照片传到本机回环地址。三张 JPEG 由 Disc Lab 从紧凑 DVD 标靶盘纹理图渲染，电脑端打开实际标定拍照页并启动实际读取任务。测试用既有格式的刻录记录模拟前置条件，未生成整盘 ISO，也未访问光驱、刻录、擦盘或向互联网传照片。

## 问题与处理

| 页面 | 语言、尺寸 | 现象 | 严重程度 | 结果及归属 | 截图 |
| --- | --- | --- | --- | --- | --- |
| 手机拍照页 | 中、英，390×844 | 上传进度、失败原因和重试在默认展开的拍摄说明下方。第一次选图失败时，首屏仍像空页面。 | 挡路 | 已修。传输中的照片和重试出现在拍摄控件下方，列表轮询期间保留重试按钮。 | `before/{zh,en}-03-uploading*.png`、`before/{zh,en}-04-failed*.png` → `after/{zh,en}-03-uploading.png`、`after/{zh,en}-04-failed.png` |
| 手机拍照页 | 中、英，390×844 | 首批上传时再选图，新一批可能一直停在“准备中”。 | 挡路 | 已修。按加入顺序处理，上传失败后保留照片供重试，后续选择仍会发送。浏览器回归在首张请求挂起时选入另外两张。 | `after/{zh,en}-04-failed.png` 至 `after/{zh,en}-05-received.png` |
| 手机拍照页 | 英，844×390；英，360×640 | 横屏吸底的拍摄控件盖住盘的下半和提示。360×640 的取景区也被控件压住。 | 难看 | 已修。短屏压缩取景区，宽横屏把取景提示移到圈的右侧。 | `before/en-844x390.png`、`before/en-360x640.png` → `after/en-844x390.png`、`after/en-360x640.png` |
| 手机拍照页 | 英，390×844 | 浏览器页标题仍是中文。 | 难看 | 已修。页标题随正文语言，回归检查标题、界面可见文字及无障碍标签。 | 标签页标题不在截图范围内，由浏览器断言验证。 |
| 首次打开过期或错误手机链接 | 中、英，390×844 | 服务直接返回 HTTP 403 JSON，用户看不到手机页的重新扫码指引。 | 挡路 | 未修。已打开的页面能显示失效及重新扫码指引。直接打开的响应在服务端验证时生成，超出本卡允许修改的文件。待服务端维护者定归属，可与 `web-errors-1201` 的措辞工作协调。 | `{before,after}/{zh,en}-08-expired-live.png` 与 `09-expired-open.png`、`10-wrong-token.png` |

## 截图和原文

截图根目录 `C:/dp-rel/tmp/phone-walk-1201/`。`before/` 有 26 张验收截图，`after/` 有 22 张。`{zh,en}` 表示文件各有中文 `zh-` 和英文 `en-` 两份。横屏和小屏文件各有一份英文截图。

| 后缀 | 截图内容 |
| --- | --- |
| `01-open.png` | 使用签发链接打开并连上电脑 |
| `02-camera-fallback.png` | 相机权限设为拒绝、取消快门选择器后回到页面，相册可点。原生系统界面不在截图内 |
| `03-uploading.png` | 通过 DevTools 协议挂起首张上传请求。修前另有 `03-uploading-scrolled.png` |
| `04-failed.png` | 首张收到模拟 HTTP 503，有重试按钮。修前另有不滚动的 `04-failed-initial.png` |
| `05-received.png` | 重试完成后电脑共收到三张 |
| `06-reading.png` | 电脑端启动读取后，手机显示读取中及用时 |
| `07-result.png` | 电脑读完，手机显示逐张结果及本次读数状态 |
| `08-expired-live.png` | 电脑撤销设备后，仍打开的手机页提示重新扫码，拍照和相册入口禁用 |
| `09-expired-open.png`、`10-wrong-token.png` | 直接打开已撤销的链接、打开错误令牌的链接 |
| `en-360x640.png`、`en-844x390.png` | 英文小屏和横屏 |

走查时出现的手机页错误原文，交 `web-errors-1201` 参考。本卡沿用这些措辞：

| 场景 | 中文 | 英文 |
| --- | --- | --- |
| 模拟 503 拒收 | `没发出去` / `电脑没收下这张：Temporary test rejection` / `重新发送` | `Not sent` / `The computer did not accept it: Temporary test rejection` / `Send again` |
| 已打开的链接失效 | `链接已失效` / `这个链接已经失效：电脑换了二维码、重新测量了，或程序重启过。` / `在电脑的拍照页重新扫码。已发的照片还在电脑上。` | `Link expired` / `This link has expired: the computer made a new code, remeasured, or restarted.` / `Scan the code on the computer’s photo page again. Photos already sent are still there.` |
| 打开失效或错误链接 | `invalid or expired photo token`（HTTP 403 JSON） | `invalid or expired photo token`（HTTP 403 JSON） |
| 读取后要求重拍 | `正对一点` / `这张没认出圆环。正对一点、离远一点重拍。` / `重拍` | `Face the disc more directly` / `The rings could not be found. Face the disc more directly and move back a little, then retake.` / `Retake` |

## 改动与验收

- `4148489` 修正 `discprobe/web/phone/index.html`，新增 `tests/test_phone_page_browser.mjs`。
- 验收报告随后的独立提交收录问题、复查数据及截图位置。

运行环境的 `TEMP`、`TMP` 指向 `C:/dp-rel/tmp/phone-walk-1201/`。浏览器命令用 `DP_TEST_BROWSER` 明确指定 chrome-headless-shell，`PHONE_TEST_SHOTS` 指向 `before` 或 `after`。

| 命令 | 结果 |
| --- | --- |
| `node tests/test_phone_page_browser.mjs`，基点 | 中英文各上传三张，电脑端显示三张并读取，手机端收到结果并验证令牌撤销。在上传和重试首屏可见性、英文标题检查处按预期失败。 |
| `node tests/test_phone_page_browser.mjs`，`4148489` | 退出 0。中英文各通过一轮，共 6 张传到电脑并完成逐张读取。每轮一张可用、两张需重拍，两轮均为暂定。390 宽无横向滚动，快门及相册触控可达，失败后可直接重试，英文页标题、正文和无障碍标签无汉字。360×640 和 844×390 的控件未盖住取景区。 |
| `node --test tests/test_photo_wire_browser.mjs` | 1 项通过。 |
| `node tests/test_phone_page.mjs`、`node tests/test_photo_wire.mjs`、`node tests/test_photocal.mjs` | 三个脚本均退出 0。 |
| `python -X utf8 -B -m pytest -n 2 --basetemp C:/dp-rel/tmp/phone-walk-1201/pytest -o cache_dir=C:/dp-rel/tmp/phone-walk-1201/pytest-cache "--ignore-glob=*b[l]ind*" tests/test_photo.py tests/test_reshoot_burn.py -k "not through_command and (phone or upload or listing or lan or photo_web_job)"` | 18 项通过。`DISCPROBE_TEST_TMP` 同样指向本卡临时目录。 |

现有 `test_reshoot_browser.mjs` 的运行路径会创建整盘 ISO，本卡用紧凑模拟盘图的手机页端到端测试复核上传和实际读取。

## 需要在真机上确认

- 用 iOS Safari、Android Chrome 分别扫电脑上的真实局域网二维码。确认同一 Wi-Fi 下能打开，电脑显示连接；如有多个电脑地址，试备用地址。防火墙、访客网络隔离和实际 Wi-Fi 连接未测。
- 真机拒绝相机权限或取消拍照后，从系统相册选两三张，再试允许相机后用后置相机和闪光灯拍摄。浏览器自动化验证了拒绝权限设置、点击快门触发选择器及相册上传。手机原生相机、相册界面、闪光灯和实际拍摄未测。
- 发图时切断 Wi-Fi，连回同一网络后点“重新发送”。本机浏览器验证采用 503 拒收，真实断网重连、后台恢复及真机安全区未测。
- 在电脑端撤销设备，先看已经打开的页面，再打开旧二维码。直接打开旧链接的服务端错误页是否加入重新扫码指引，待服务端维护者决定。

STATUS: DONE
