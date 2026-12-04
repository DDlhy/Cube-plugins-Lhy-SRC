# 来源与许可

系统占用功能包采用 AGPL-3.0-only，完整许可见 LICENSE。

数据读取口径和原生数据行参考并改写自 [WenHuaYiYang/Chaos-Module](https://github.com/WenHuaYiYang/Chaos-Module/tree/b2dcd6b9315552d5becce52a2181cc322f8f9a51)，提交 b2dcd6b9315552d5becce52a2181cc322f8f9a51：

- supervisor/src/text.rs：CPU /proc/cpuload、内存 Umem 行和储存最大容量挂载的口径。此包改用有界流式解析，统一文字与进度条的数据源，支持容量单位和小数，异常显示暂不可用。
- supervisor/src/fw_api/page.rs、gfx.rs、state.rs：原生数据行、字体样式、进度条和固件接口。改用灰色轨道、白色填充；全部业务界面位于三个原生行内。
- symbol/10p-3.101.043/：定时器删除等精确固件符号；注意不采用 ports/rw6 或 fw-p65 的地址。
- docs/NOTIFICATION-ICON-ABI.md：p67 删除事件 0x24 和事件对象布局。删除回调只清除台账。

vendor/cube 中的 SDK、注册入口、链接脚本、布局处理、包格式工具和第三方声明原样取自 [Chaos-Module/Cube](https://github.com/Chaos-Module/Cube/tree/f5751596f7c5fef6d0b051faefdfba2b68dfb292)，提交 f5751596f7c5fef6d0b051faefdfba2b68dfb292。保留其许可与上游来源。实际 ELF 和容器校验使用该提交 crates/core 的 cubectl。

tests/elf_loader.py 的 ELF 重定位适配器摘自相同 Cube 提交的 tests/arm_smoke.py；测试其余部分为本功能包新增。

1.0.2 的换行测量使用相同 Cube 提交 crates/device/src/firmware.rs 中的 label_long（0x0C588BF9）、layout（0x0C588091）和 coords（0x0C588769）精确 .043 包装。构建从已核对 SHA-256 的 AP 提取指纹，激活前一并检查；不据此宣称真机验收通过。

图标为本次手工绘制的原创 SVG 矢量设计，源文件位于 assets/system-usage.svg，不包含嵌入位图、字体或外部资源。构建使用固定版本的 resvg_py 渲染，再按设备要求进行 BGRA 编码和圆外透明处理。

只适配小米手环 10 Pro 固件 3.101.043，AP SHA-256 为 519307675665e4866d722a8119a98589c397b614ac3294cb87bfc86de45756ec。构建检查精确 AP；激活前检查所调用固件入口的指纹。不分发固件。主机和 ARM 适配器测试不等于真机显示、触摸、滚动、功耗验证。
