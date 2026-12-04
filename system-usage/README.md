# 系统占用 · Cube 功能包

适用：Cube 1.0.0、小米手环 10 Pro、固件 **3.101.043**。

功能首页业务区只有三项，顺序固定：**CPU占用、内存占用、储存占用**。每项均在原生列表卡片内部显示名称、实时数据和圆角进度条；轨道灰色 `#676767`，填充白色 `#FFFFFF`。保留 Cube 自动提供的图标、版本、“启用功能”和“删除功能”。

CPU 显示一位小数的百分比。内存和储存的副标题固定分两行：第一行“已用/总量”（斜杠两侧无空格），第二行百分比，例如 `19.0MB/30.0MB` 换行 `63.3%`。每秒请求刷新，只有 Cube 调用当前页面渲染时才读取数据；定时器不读取文件、不操作界面。没有新增功能入口、详情页、后台服务或持久化设置。

## 安装

1. 确认手环型号、固件匹配，并已安装、注册 Cube 1.0.0。
2. 用已有文件传输工具将 `system-usage.cube` 放到手环 **`/data/cube/plugin/`**。
3. 返回系统应用列表，再进入 Cube，等待自动导入，然后打开“系统占用”。
4. 底部可用 Cube 自带的开关停用功能，或二次确认删除。无需安装 Chaos。

当前功能包版本为 **1.0.3**（version_code 4），采用可编辑的 SVG 图标。容量与百分比强制分行，进度条按文字实际高度下移，文字与进度条之间保留完整一行空白；卡片高度和后续列表项同步重排。已安装 1.0.0～1.0.2 时，投递新版并重新进入 Cube 即可热更新。

不能读取或解析某一项时，该项显示“暂不可用”及空进度条；正常的 `0.0%` 会明确显示。恢复可读后自动恢复。

## 数据与实现

- CPU：`/proc/cpuload` 首个有效 CPU 行，沿用 Chaos 在单核设备上的口径。
- 内存：`/proc/meminfo` 中标记为 `Umem` 的分配器行，不依赖固定行号。
- 储存：`/proc/fs/usage` 中容量最大的有效挂载，按 1024 进制解析 B/K/M/G/T，数值和进度共用同一份解析结果。
- 原生行使用 Cube SDK 注册和缓存，进度条、名称与数值均为该行的子对象，随行滚动和销毁。
- 间距通过同款字体的空白标签测量，不写死字体行高或进度条纵坐标；副标题变为多行、恢复单行或字体尺寸变化时，重新计算卡片高度，并通知 Cube 重排后续功能行和管理项。
- 刷新复用对象，只在数值变化时更新；删除事件用代际标签清除句柄记录。启停幂等，停用删除唯一采样定时器；旧回调保持安全，符合 Cube 的模块驻留约定。
- 包激活前核对所调用固件入口的 16 字节指纹；构建先核对整个 AP 的 SHA-256。不支持其它固件。

## 从源码构建

需要 Python 3.11+、Rust 1.85.1、Git，以及精确 .043 AP 或 OTA。只为编译 Cube 桌面校验器使用 Rust；功能包本身用 C 编写。构建不需要重编 Cube 主程序。

```sh
python3 -m venv work/venv
. work/venv/bin/activate
python -m pip install -r requirements-dev.txt
rustup toolchain install 1.85.1 --profile minimal

git clone https://github.com/Chaos-Module/Cube.git work/Cube
git -C work/Cube checkout f5751596f7c5fef6d0b051faefdfba2b68dfb292
cargo +1.85.1 build --locked --manifest-path work/Cube/Cargo.toml \
  -p cubectl --target-dir work/cargo-target

python build.py --firmware /path/to/vela_ap.bin \
  --cubectl work/cargo-target/debug/cubectl
```

输出 `dist/system-usage.cube`、`module.ko`、`icon.png`、`icon.bin` 和 `build-report.json`。可用 `--zig` 或 `--lld` 显式选择 Zig 和 rust-lld 可执行文件。

`assets/system-usage.svg` 是可编辑的矢量图标源文件，无嵌入位图或字体依赖。构建直接渲染成 Cube 强制要求的 **90×90** BGRA 图标并将圆外 alpha 清零。`vendor/cube` 保留固定版本的 SDK、注册入口与打包工具，最终校验由 Cube 共用核心完成。

## 验证

```sh
python -m ruff check build.py tests
python -m ruff format --check build.py tests
SYSTEM_USAGE_AP=/path/to/vela_ap.bin \
  python -m unittest discover -s tests -p 'test_*.py' -v
```

23 项测试包括实际 C 解析器和格式化器，以及实际 ARM `module.ko` 的重定位、注册、三行布局、行内进度条、多行副标题与整行留白、换行数增减后的卡片和管理项重排、字体尺寸变化、24 个缓存页面实例、重复刷新、反复启停、对象销毁重建、迟到回调、错误固件拒绝和读取失败恢复。ARM 测试模拟固件调用，不是完整固件模拟器。

本次已通过 Cube `cubectl verify-elf`、`cubectl inspect`，以及 Cube-plugins 包结构和元数据校验。**未进行真机验证**。安装后仍需检查文字与条形布局、滚动、退出再进入、息屏恢复，以及开关停用。示意图使用测试数据，不能当作真机截图。

许可证为 AGPL-3.0-only。Chaos 与 Cube 的固定提交、具体参考文件、图标来源和验证边界见 [NOTICE.md](NOTICE.md)。分发二进制时请一并提供完整对应源码及许可。
