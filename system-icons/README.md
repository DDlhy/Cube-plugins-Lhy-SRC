# 系统图标 · Cube 功能包

面向 Cube 1.0.0 / 小米手环 10 Pro / 固件 **3.101.043**。
功能 ID：`system-icons`；版本：`1.0.4`；许可证：AGPL-3.0-only。

首页业务内容只有“更换图标”和“说明”。Cube 自动附加图标、版本、启停和功能删除项。
“说明”使用平台白色换行文字，显示在黑色页面上。

## 安装与投递

1. 安装并注入 Cube，将 `system-icons-1.0.4.cube` 放到手环 `/data/cube/plugin/`。
2. 从系统应用列表重新进入 Cube，等待导入“系统图标”。
3. 每套图标放进一个名称目录：

```text
/data/cube/system-icons/icon/
  极光/
    activities.bin
    activities_anim.bin
    alarm.bin
    animations.bin
  Minimal/
    settings.bin
    ctrl_setting.bin
```

4. 进入“系统图标 → 更换图标”，点击图标包的单选项。切换分批执行，等待数秒后返回桌面。

图标文件、桌面 stem、系统 UI stem、原生图片、CIA1 索引、DGF1 动画格式与 Chaos 保持一致。
这里直接放 **解包后的图标文件**；Chaos 的 p67 投递容器或整个 CIPK `pack.bin` 不作为图标文件读取。
原来的 Chaos 投递 Lua 仍写旧路径，投递本插件时使用以上目录。

最多显示 8 个目录，名称支持中文和空格，最多 63 个 UTF-8 字节；忽略隐藏目录和符号链接。
保持扁平结构。覆盖正在使用的包之前先选择“系统原图标”，投递完成后重新进入列表再选择。
不需要 `index.txt`，也不要求包中包含全部图标。缺失或无效的桌面图片保留/恢复系统原图。
系统 UI 的新图在退出重进对应页面后显示。

动态包需同时保留 96×96 静态封面、对应 `_anim.bin` 和 `animations.bin`；
支持旧静态图片尺寸，控制中心等系统 UI 素材保留原尺寸。
上游格式说明：<https://github.com/WenHuaYiYang/Chaos-Module/blob/b2dcd6b9315552d5becce52a2181cc322f8f9a51/docs/ICON-PACKS.md>。

## 选择、删除与停用

- 首次点击图标包：选中并应用，保存选择。
- 再点已选包：该行提示“再次点击删除”。
- 在 5 秒内继续点击同一行：先恢复系统图源，再删除该包的扁平 `.bin` 文件及目录。
- 点击其他包、返回首页，或 5 秒内未确认：取消删除提示。
- “系统原图标”始终保留，不能删除。
- 停用恢复系统图标、移除文件钩子和定时器；再次启用、重启或热更新后恢复保存的选择。

删除不递归处理目录，不跟随符号链接；出现子目录、非图标文件或写入失败时报告失败，保留未删除内容。
Cube 删除本功能时保留业务数据目录，与平台规范一致。需要删除图标包时在本插件列表内操作。

启用前请在 Chaos 中选择系统原图标，并关闭它的资源图标钩子，避免同时控制同一资源。
本功能使用 LVGL 文件驱动的 open 回调。若另一模块随后接在本功能的回调之上，无法安全摘除时会拒绝停用；
先停用后接入的资源钩子再重试。旧代码和播放器缓冲按 Cube 规范保留到重启。

## 源码构建

准备 Rust **1.85.1**、`thumbv8m.main-none-eabi`，并安装 Cube 开发指南的 Python 依赖。
需要完整 Cube 源码及精确外部固件；不需要 Chaos 工程参与编译。

```sh
git clone https://github.com/Chaos-Module/Cube.git /path/to/Cube
git -C /path/to/Cube checkout 1ab415e0d84f8bd70a4d0bb8d2ba59ee8c071499
python3 -m pip install -r /path/to/Cube/requirements-dev.txt
rustup target add thumbv8m.main-none-eabi --toolchain 1.85.1
python3 tools/build.py --cube-root /path/to/Cube --firmware /path/to/vela_ap.bin --check
```

也接受精确完整 OTA。构建核对 SHA-256 和 37 组运行时指纹，生成：

```text
dist/system-icons-1.0.4.cube
dist/build-report.json
```

`assets/icon.svg` 为可编辑矢量图。构建自动生成预览和符合 Cube 规范的 90×90 BGRA 圆形图标。
公共 SDK 和功能包规范以 Cube 的 `docs/DEVELOPMENT.md` 为准。

## 验证范围

`--check` 单独执行本功能的主机状态/路径/映射/持久化测试，以及实际 ARM 模块的集成检查。
ARM 检查覆盖三页内容、单选与三次点击删除、中文长目录名、短读写、静态缺件恢复、DGF1 解码播放、
息屏与滚动门、系统 UI 路径重定向、设置失败重试、删除边界、启停和新旧代次交接、错误固件拒绝。
固件显示、文件系统、调度器及注册表由适配器建模，ELF 加载和插件业务代码实际执行。
这些检查不接入 Cube 的主平台 CI。

**尚未完成目标手环真机验收。** 需验证图标显示、触摸、转场、息屏恢复、动画帧率与功耗、
删除/停用恢复，以及与其他原生模块同时运行的稳定性。验证详情和产物身份见 `dist/build-report.json`。

源码来源与适配边界见 `PROVENANCE.md`。
