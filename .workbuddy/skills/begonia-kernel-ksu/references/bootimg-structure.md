# boot.img 结构与手工打包（begonia / MTK v2 header）

来源：2026-12-11~12 两轮实战。stock 参照物：`axion/.vendor/kernel/boot.img`（64MB，恰为 67108864 字节）。

## 页布局（page_size=2048，header v2）

```
@0        2048B header（ANDROID! 魔数）
@2048     kernel 区（kernel_size @0x08）
@align(2048+kernel_size)      ramdisk（ramdisk_size @0x10）
@align(ramdisk结束)            ★ v2 独立 dtb 段（163025B 板级 dtb）
其后到 64MB                   零填充（stock 尾部 89KB 是分区 dump 垃圾，新镜像要清掉）
```

## header 关键字段（实测值）

| 偏移 | 字段 | stock 值 |
|---|---|---|
| 0x08 | kernel_size | 0xcc2831（纯 gzip Image，解压 31469584B，**无 dtb 尾**）|
| 0x10 | ramdisk_size | 0x19a1ea |
| 0x14 | ramdisk_addr | 0x47c80000 |
| 0x20 | tags_addr | 0x4bc80000 |
| 0x24 | page_size | 2048 |
| 0x2c | os_version | 0x200001ab |
| 0x28(40) | header_version | 2 |
| 64~576 | cmdline | `bootopt=64S3,32N2,64N2 androidboot.init_fatal_reboot_target=recovery ...` |
| 576 | id[8] | mkbootimg 累计 sha1 前 4 字节 ×5（**bootloader 不校验，信息性**）|
| 1648 | ★ dtb 段大小 | 163025（= 板级 begonia dtb）|
| 1652 | ★ dtb_addr | 0x4bc80000（LK 按此加载独立 dtb 段）|

注意：这个 MTK v2 header 的字段排布与标准 AOSP v2 不同（标准 v2 在 1648 是 header_size=1660），对比字段时按上表实测偏移。

## ★ 生死线：独立 dtb 段

- bootloader（MTK LK）**单独**从 ramdisk 之后的页对齐位置加载 163025B 板级 dtb，与 kernel gzip 内是否带 dtb 尾**无关**。
- 该段缺失/全零 → 循环重启（"系统被摧毁"警告 + 重启）。2026-12-11 首次手工打包、2026-12-12 CI `pack_boot.py` 两次翻车都是这一条。
- kernel 部分用 `Image.gz`（纯）或 `Image.gz-dtb`（带 251517B 尾 = 板级 163025 + mt6785 基础 88492，顺序板级在前）都实测能开机。
- 提取方法：`dtb_off = align(align(2048+kernel_size)+ramdisk_size)`，取 `dtb_size@1648` 字节，魔数应为 `d00dfeed`。

## 打包正确姿势

1. **优先用仓库 `ci/pack_boot.py`**：已内置 stock dtb 段恢复（`ci/stock_dtb.bin`）+ 打包自检（gzip 解压校验 + dtb 段位置/魔数校验）。素材三件套都在 `ci/`（stock_header.bin / stock_ramdisk.gz / stock_dtb.bin）。
2. 用 magiskboot 也可（历史 TS9 即此路线，`/tmp/magiskboot repack boot.img out`），它会自动保留 dtb 段。
3. 手写脚本必须：复制 stock 头 → 只改 kernel_size/ramdisk_size（dtb 段字段原样保留）→ kernel、ramdisk、**dtb 段**依次页对齐写入 → 零填充到 64MB → 自检。
4. 自检清单：gzip 能解压；ramdisk cpio 内容与 stock 一致；dtb 段魔数 `d00dfeed`；总大小 ≤ 64MB。

## 验证手段（刷机前）

```python
# 结构对比法：新镜像 vs 已知能开机的镜像（axion/dist/boot_ts9_uapi5.img）
# 逐项比：kernel 解压大小、dtb 尾内容、ramdisk 解压内容、header 字段（除 size/id 外应逐字节一致）
```
历史结论：ramdisk 大小不同不代表内容不同（gzip 压缩级别差异）；Image 有几万字节随机差异多为行号/时间戳抖动，同源同工具链下无功能影响。
