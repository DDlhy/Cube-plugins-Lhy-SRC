# 格式来源与第三方声明

## Cube

- 来源：https://github.com/Chaos-Module/Cube
- 参考提交：`1ab415e0d84f8bd70a4d0bb8d2ba59ee8c071499`
- 许可：AGPL-3.0，原作者及贡献者保留版权。完整许可见 `LICENSE`。
- `src/formats.js` 的 p67 容器布局参考并改写 `tools/installer.py`；Lua LVGL 对齐、`SCRIPT_PATH` 和表盘资源约定参考其安装器。`vendor/logo.svg` 为本次 Cube system-icons 功能包 1.0.4 中制作的白底淡彩图标，不含原项目的商业素材或字体。

## Chaos-Module

- 来源：https://github.com/WenHuaYiYang/Chaos-Module
- 参考提交：`b2dcd6b9315552d5becce52a2181cc322f8f9a51`
- 许可：AGPL-3.0，原作者及贡献者保留版权。完整许可见 `LICENSE`。
- `src/formats.js` 的 CIPK、DGF1、CIA1 和原生图片布局参考 `tools/build_icon_pack.py`、`tools/build_gif_icon.py`、`tools/gen_chaos_icon.py`；预览编码参考 `tools/gen_preview.py`。`vendor/mappings.json` 的 38 个桌面 stem 顺序来自 `supervisor/src/icon_apply.rs`，系统 UI stem 来自 `supervisor/src/res_hook.rs`。
- `delivery.lua` 的 Lua LVGL 和图标投递资源约定参考其投递器，投递路径改为 Cube 的功能包目录，写入流程改为分块回读校验、临时目录和备份目录切换。

## gifuct-js 与 js-binary-schema-parser

- https://github.com/matt-way/gifuct-js ，版本 2.1.2。
- https://github.com/matt-way/jsBinarySchemaParser ，版本 2.0.3。
- MIT，Copyright (c) 2015 Matt Way。
- 使用代码打包在 `vendor/gifuct.min.js`，原始包版本与完整性由 `package-lock.json` 锁定；完整 MIT 许可保留于 `vendor/gifuct-js-LICENSE.txt` 和 `vendor/js-binary-schema-parser-LICENSE.txt`，同时嵌入生成的 HTML。

## 构建与测试工具

esbuild 仅用于重建 GIF 解析器 bundle；Python、Node.js、Playwright、Pillow、Lupa 和 Chromium 仅用于构建、校验或截图，不打包进设备 Lua。各工具遵循各自许可。测试截图中的示例图形与界面为本次实现，字体由浏览器和手环系统提供。

对应源码随本分发提供；上游参考链接不替代本制作器的对应源码。格式一致性和模拟测试通过不等于真机验收通过。
