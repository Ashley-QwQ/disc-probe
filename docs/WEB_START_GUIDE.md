# 新手引导

大厅左上角的“看看怎么刻”，或设置里的“打开引导”。文字在 `guidance.mjs`，页面在 `guide.js`，图在 `guide-art.mjs`（都在 `discprobe/web/home/`）。刻录机用大厅的图，手、手机和光盘在 `guide/`，是同一套模型渲的；盘上的图案和辅助线是叠上去的 SVG。

图的样式单独放在 `guide-art.css`。“错 / 对”那对图由 `shootPair()` 画，拍照页（`photocal.js`）和手机页（`web/phone/index.html`）也用它；手机没有电脑页的权限，所以这几个文件在 `webui.py` 的放行名单里，改文件名要一起改。

## 两个视图

- **三步**：为什么不能直接刻、要准备什么，然后是测量盘、检查盘、你的图。1280×720 不用滚动。检查盘那一步画了错的拍法（手机和盘平行，闪光直接反射回镜头）和对的拍法（盘斜 20–30°）。按钮跟着进度变，直接打开测量、刻检查盘或新作品。
- **刻完后看不到图？**：看盘的姿势（穿西装的无面模特，`guide/look_*.webp`；盘上的图、光和标注是 `lookArt()` 叠上去的 SVG）、三条排查、搜报错（`discprobe/data/troubleshoot.json` 的离线条目）。刻完页的“看怎么打光”和报错里的“排障”用 `openTrouble()` 直接进这里。

Esc 关闭，焦点回到打开它的按钮。

## 进度从哪来

`threeDiscs()` 读 `/api/state` 的结果文件。测量盘测完才打勾；检查盘要有能用的照片才打勾；“你的图”从不打勾，因为程序看不到盘上有没有图。盘种先看光驱里的空白盘，没有就用上次那批。蓝光没有检查盘，第二步会跳过。

## 盘数

三张是目标，偏得多时要第四张，所以让人准备四张。标定页和新作品页的说法来自同一个文件里的 `discGoal` 和 `discRoute`。

## 测试

```
node tests/test_start_guide.mjs
node tests/test_flow_navigation_browser.mjs
node tests/test_afterburn_browser.mjs
```
