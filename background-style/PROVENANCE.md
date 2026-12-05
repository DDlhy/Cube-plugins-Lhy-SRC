# 来源记录

本功能为独立 Cube 功能包，新增适配代码编写于 2026-12-05。

| 来源 | 固定版本 | 用途 |
| --- | --- | --- |
| [Chaos-Module/Cube](https://github.com/Chaos-Module/Cube) | `656ffc493f02ed369753a13c41394b6e786eacfc` | Cube SDK、入口、链接脚本、包构建工具、生产校验器、ARM 目标测试驱动。 |
| [WenHuaYiYang/Chaos-Module](https://github.com/WenHuaYiYang/Chaos-Module) | `b2dcd6b9315552d5becce52a2181cc322f8f9a51` | 四区域 Corona 适配、V3 模糊、控制中心按钮、滤波器、上游原生测试。 |
| [Chaos-Module/Cube-plugins](https://github.com/Chaos-Module/Cube-plugins) | 构建时 HEAD，详见 `source-versions.json` | 独立包格式校验；其 `.cube-revision` 固定的 `f5751596f7c5fef6d0b051faefdfba2b68dfb292` 生产校验器也用于交付检查。 |

`vendor/chaos` 保留上述 Chaos 提交的代码。1.0.1 在 `supervisor/corona_blur.c` 的按钮实现 include 处增加了 `CUBE_CC_BUTTONS_IMPLEMENTATION` 可选适配入口，默认仍引用原文件；其余 vendored 文件保持原字节。功能包通过该入口使用 `cube_cc_buttons.inc` 和 `cube_cc_pixels.h`，二者改编自同一提交的按钮及像素实现，增加移动时更新、分数像素取样、两份纹理及发布前同步。

新增 `engine.c` 管理四区域配置和可恢复的背景透明度台账。1.0.1 将启动器透明根改为真实业务根并排除控制中心按钮子树。`notification_icon.inc` 改编自 Chaos 的 `notification_icon.rs` / `background_assets.rs`，仅在运行时读取系统空消息图标、清除纯黑调色板 alpha，恢复时重新设置原始路径，并通过 GPU 空闲和缓存失效后释放自有缓冲。未复制 Chaos 的主程序、连接功能或完整设置 UI。

`vendor/cube-sdk` 的两个文件逐字保留自上述 Cube 提交。源码包内 `vendor/cube` 为该版本的源码，排除无关的预编译 `.cube` 文件；它供构建、生产校验和 ARM 检查使用，不部署到设备。

Corona 的上游为 [AstralSightStudios/Canopus-Module-Corona](https://github.com/AstralSightStudios/Canopus-Module-Corona)，按其原始声明使用 AGPL-3.0-only。保留原许可及来源说明：

- `vendor/chaos/supervisor/corona_vendor/LICENSE`
- `vendor/chaos/licenses/CANOPUS-MODULE-CORONA-NOTICE.txt`

SysPatch 滤波器及 LVGL 来源说明、许可证保留于 `vendor/chaos/supervisor/syspatch_blur/`。新增 C 适配和脚本同样按 AGPL-3.0-only 发布。

图标原图由用户提供，保留于 `assets/icon-original.png`；`tools/icon.py` 只进行规范所需的尺寸、通道和圆外透明处理。透明背景资源由零像素和原生图像头生成，不包含固件资源或商业素材。

原生测试按原样引用上游夹具。其中控制中心按钮夹具固定断言 500ms 采集间隔，而当前生产默认值为 800ms；`tools/check.py` 对该夹具显式设置 500ms，保留其测试内容和生产默认值不变。实际 ARM 模块测试使用交付包的 800ms 默认值。

原生模型和 ARM 检查均为离线验证，不冒用上游的真机状态。1.0.1 的两个新增 C 回归直接包含本包的按钮适配器与像素代码；原版 14 项夹具仍检查未改动的上游实现，不以旧版“滑动时冻结”的断言验证新行为。新 ARM 回归执行实际交付模块，并模拟固件/VFS/GPU 叶子接口。

另从精确 OTA 的 `vela_resource.bin` ROMFS 中核验系统 `app/notifications/no_message.bin`：10,252 字节，SHA-256 `5c7a938ab677293e148412b27355c2efe6465553927933d9cde23801cafa0949`；其使用中的第 0 项为不透明纯黑。以此真实外部资源执行附加 ARM 检查，确认仅该背景 alpha 改变。固件和此原始图标均不进入分发包。
