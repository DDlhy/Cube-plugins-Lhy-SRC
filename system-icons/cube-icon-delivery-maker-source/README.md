# Cube 图标投递器制作 1.0.0

单文件离线 HTML。选择图标素材后，生成可安装的 **Lua 表盘 `.bin`**；在手环上打开表盘、点击“投递图标”，即可写入 Cube 的系统图标包目录。

## 使用

1. 用近期版本的 Chrome、Edge 等浏览器打开 `cube-icon-delivery-maker.html`。制作过程在浏览器本地完成，无需安装 Node、Python，也不依赖 CDN。
2. 填写图标包名称，添加文件或整个素材文件夹。文件名与图标 stem 一致时自动匹配；其他文件在下拉框中选择对应图标。可先点“填入示例素材”体验。
3. 点“生成 Lua 表盘 .bin”，保存下载文件。允许浏览器下载文件；若未自动保存，可点“再次下载”。
4. 通过 AstroBox 等工具将生成的 `.bin` **作为表盘安装**，在手环上打开该表盘，点击“投递图标”，等待写入与回读校验结束。
5. 打开 `Cube → 系统图标 → 更换图标`，选择刚投递的图标包。

投递结果为扁平目录，不需要 `index.txt`：

```text
/data/cube/system-icons/icon/<图标包名称>/
    alarm.bin
    weather.bin
    alarm_anim.bin      # 有动画时
    animations.bin     # 自动生成的 CIA1 索引
```

搭配此前制作的 Cube `system-icons` 功能包使用，目标为小米手环 10 Pro、固件 **3.101.043**。名称可含中文，限制为 1–63 个 UTF-8 字节，不能以点开头或包含路径分隔符、冒号和控制字符。当前功能包最多显示 8 个图标包。

## 素材

| 输入 | 处理 |
| --- | --- |
| PNG、独立 SVG | 自动居中裁切、圆形遮罩、缩放到 96×96，输出原生 BGRA BIN；仅用于桌面应用图标 |
| GIF | 保留合成后的全部帧、逐帧时长与循环次数，生成 DGF1 动画及首帧封面；仅用于桌面应用图标 |
| 原生静态 `.bin` | 校验后原样保留，系统 UI 图标也保持原尺寸 |
| `<stem>_anim.bin` | 导入已有 96×96 DGF1，需要配套同一 stem 的 96×96 静态封面 |
| `animations.bin` | 导入时校验 CIA1，导出时依据实际动画重新生成 |

同一 stem 可提供一张静态封面和一份 GIF/原生动画；静态封面优先于 GIF 自动封面，与导入顺序无关。缺失的图标由功能包保留或恢复为系统原图。

单张原生静态 BIN 上限 512 KiB，单份 DGF1 上限 1 MiB；GIF 限 1–256 帧，每帧需含有效时长。调色板最多 256 色（含透明色），颜色较多的动画会进行量化。单个源文件上限 16 MiB，所选源文件总计不超过 64 MiB，导出的 CIPK 最多 256 个文件且小于 16 MiB。SVG 请使用不含脚本、外部图片或外部样式的独立文件。

## 同名覆盖

覆盖正在使用的同名图标包之前，先在 Cube 中选择“系统原图标”。投递器先检查完整 CIPK，再写隐藏临时目录；每个文件均分块写入并回读比对，全部通过后再切换目录。同名包会整体替换，旧包独有的文件随之清理。写入失败时可点击“重试投递”，再次投递会处理上次留下的临时目录或备份。

表盘投递完成后重新进入 Cube 的图标列表选择即可。表盘本身不会自动切换 Cube 当前选择。

## 构建源码

需要 Python 3.11+ 和 Node.js 20+。仓库已带 GIF 解析器和许可文件，重建 HTML 不需要下载依赖：

```sh
python3 build.py
```

输出在 `dist/cube-icon-delivery-maker.html`。若修改 GIF 解析依赖，使用锁定版本重建 vendor：

```sh
npm ci
npm run vendor
python3 build.py
```

`delivery.lua` 为表盘脚本；`src/formats.js` 实现 p67/CIPK/DGF1/CIA1；`src/media.js` 处理素材；`src/app.js` 和 `src/shell.html` 为界面；`vendor/mappings.json` 固定与 Chaos 一致的图标名称及索引顺序。

## 验证

```sh
python3 -m pip install -r requirements-test.txt
git clone https://github.com/Chaos-Module/Cube /path/to/Cube
git -C /path/to/Cube checkout 1ab415e0d84f8bd70a4d0bb8d2ba59ee8c071499
git clone https://github.com/WenHuaYiYang/Chaos-Module /path/to/Chaos-Module
git -C /path/to/Chaos-Module checkout b2dcd6b9315552d5becce52a2181cc322f8f9a51
python3 tests/check.py --cube-root /path/to/Cube --chaos-root /path/to/Chaos-Module --chromium /usr/bin/chromium
```

测试环境中，浏览器完成素材导入及实际下载；生成的容器与 Cube 生产打包器逐字节一致，并通过 Chaos 的 CIPK/DGF1 校验。GIF 透明合成和 disposal 2/3 与 Pillow 对照；Lua 模拟文件系统覆盖同名替换、短读、失败回滚及中断恢复。320、375 和 1280 像素视口检查通过。

测试时阻断了外部网络，页面没有发起外部请求。当前测试浏览器被管理策略禁止打开 `file://`，因此使用临时本地 HTTP 服务验收，未直接验收本地文件入口。**尚未进行真机安装、显示和文件系统验证。**

## 许可

本制作器和 Lua 脚本使用 AGPL-3.0-only。源码与许可随分发包提供，格式来源及第三方许可见 `THIRD_PARTY_NOTICES.md`、`LICENSE` 和 `vendor/*-LICENSE.txt`。
