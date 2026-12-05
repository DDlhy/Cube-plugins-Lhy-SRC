# 许可与来源

本功能包采用 **AGPL-3.0-only**，完整许可证保存在 `LICENSE`。
分发修改后的二进制时需提供对应源码、许可证及构建方式。

## Chaos-Module

来源：<https://github.com/WenHuaYiYang/Chaos-Module>

精确提交：`b2dcd6b9315552d5becce52a2181cc322f8f9a51`。

| 本包文件 | 上游来源与保留内容 |
|---|---|
| `src/icons.rs`、`src/stems.rs` | `supervisor/src/icon_apply.rs` 的 38 个桌面 stem、应用注册表查找、原图保存、图源替换、分批刷新、日历特例与恢复顺序 |
| `src/rules.rs` | `supervisor/src/res_hook.rs` 的 106 条系统 UI 资源映射，保持原顺序和文件名 |
| `src/res_hook.rs` | 同文件的 LVGL `/` 驱动 open 回调重定向、缺件回退、勿扰帧匹配及缓存退役；本包持有/摘除字段钩子，不扫描 RAM 查找驱动链表节点 |
| `src/animation.rs` | `supervisor/src/icon_pack_animation.rs` 的 CIA1、DGF1 流式读取、双缓冲、可见图标调度、失败回退和缓冲生命周期 |
| `src/frames.rs` | `supervisor/src/dynamic_icon_frames.rs` 的有界元数据、帧时间选择和 PackBits 变体解码；移除 Chaos 自身嵌入动画 |
| `src/fw_api/`、`src/mem.rs` | `supervisor/src/fw_api/{sys,fs,event,glass,dynamic_icon}.rs`、`fwaddr.rs` 与 `mem.rs` 的精确 p67/.043 地址、结构布局、图像对象、屏幕/转场/滚动门和指针检查 |

适配：把固定数字包号及 `/data/chaos/icons/` 改为 `/data/cube/system-icons/icon/<名称>/`；
使用独立的目录扫描与删除队列、Cube 的三页 UI 和生命周期、独立 CRC 双槽设置。
中文名称允许 UTF-8 字节进入路径，注册表查找上限增至 255 字节。
替换原有 Chaos 页面、确认框、清单、远程控制与全局维护定时器依赖。
保持原生图片、CIA1 和 DGF1 文件内容格式。

不包含上游字体、图标素材、固件、网络协议或内嵌 Chaos 动画。
静态地址、描述符和所有权依据来自该精确提交；其已有主机或设备证据不提升为本插件的真机通过结论。

## Cube

来源：<https://github.com/Chaos-Module/Cube>

精确提交：`1ab415e0d84f8bd70a4d0bb8d2ba59ee8c071499`。

- `vendor/cube-sdk/src/lib.rs` 保留公共 Rust SDK；Cargo 元数据展开后可独立构建。
- `src/settings.rs`、`tools/build.py`、`tools/verify_firmware.py` 参考同仓库 `example-plugin/launcher-layout/` 的双槽提交、构建与固件核对实现。
- 使用生产 `tools/module.ld`、`tools/elf.py`、`tools/package.py`、`cubectl` 链接和校验；未另写宽松 ELF/包校验器。
- `tools/arm_check.py` 使用生产 `tests/arm_smoke.py` 的 ELF 重定位加载器及 CPU 外壳，直接加载本插件，独立提供 VFS、UI、注册表、动画和调度模型。

本功能不修改 Cube 主程序或其 CI。页面、CBA1/CBR1、元数据及资源规范见该提交的 `docs/DEVELOPMENT.md`。

## 图标

`assets/icon.svg` 为本功能新绘制的 SVG，采用纯白圆底、明亮浅绿、浅黄、粉红与淡紫配色的圆形应用图标，分别描绘时钟、天气、心率和设置。
未使用上游商业素材或外部图像。`tools/icon.py` 通过 resvg/Pillow 生成 90×90 BGRA 图标，圆外 alpha 清零。

## 固件输入与验证边界

外部 AP：13,795,728 字节，SHA-256：

`519307675665e4866d722a8119a98589c397b614ac3294cb87bfc86de45756ec`

构建与激活使用同样的 37 组代码样本；样本偏移和原始字节见 `tools/firmware-samples.json`，
运行时样本见 `src/fw_api/signatures.rs`。构建工具重新从精确 AP 核对样本与运行时表一致。
固件本体不进入源码或功能包。ARM 验证实际执行插件；固件 API 由模型提供，不代表完整固件或目标硬件运行。
