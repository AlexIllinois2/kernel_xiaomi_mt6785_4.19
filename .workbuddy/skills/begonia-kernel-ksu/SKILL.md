---
name: begonia-kernel-ksu
description: Redmi Note 8 Pro (begonia/MT6785/4.19 非GKI) axion 2.9 内核 + KernelSU-Next 集成的全流程技能：编译修复、boot.img 手工打包（v2 独立 dtb 段是生死线）、GitHub CI 构建发布、刷机 bootloop 排查（expdb 抓 panic）。触发词：begonia 内核、MT6785、KSU/KernelSU 集成、boot.img 打包、循环重启/系统被摧毁、kernel CI、刷机排查。
agent_created: true
---

# begonia 内核 KSU 集成（MT6785 / 4.19 非GKI）

begonia（Redmi Note 8 Pro, MT6785, 4.19 非 GKI）axion 2.9 内核集成 KernelSU-Next legacy 手动 hook 的完整经验，含两轮实战踩坑（2026-12-11~12）已验证的最终方案。

## 项目关键路径

- 内核 git 仓库（已推送 GitHub）: `axion/.vendor/kernel/kernel_xiaomi_mt6785_4.19-lineage-23.2`（分支 `ksu-next`，remote `github` = AlexIllinois2/kernel_xiaomi_mt6785_4.19）
- 修复参考树（只读）: `axion/.work/kernel_xiaomi_mt6785_4.19-lineage-23.2`
- stock 素材: `axion/.vendor/kernel/boot.img`（原始 boot）；仓库内 `ci/stock_header.bin` / `ci/stock_ramdisk.gz` / `ci/stock_dtb.bin`
- CI: `.github/workflows/build-release.yml`，push `v*` tag 自动构建并发布 `boot-ksu-next.img`
- 已验证成品: `axion/dist/boot_v02_dtbfix.img`（可正常开机 + KSU root）

## 工作流程

### 修改内核并构建（本机无交叉工具链时走 CI）

1. 在 git 仓库改源码（手动 hook 已就位：fs/exec.c、fs/open.c、fs/read_write.c、fs/stat.c、kernel/reboot.c + drivers/kernelsu）
2. 提交推送 + 打 annotated tag（`git tag -a vX.Y -m "..."`）触发 CI；构建细节见 `references/build-pitfalls.md`，CI 流程与发布后验证见 `references/ci.md`
3. 不要在本地手编内核（系统无 aarch64-linux-gnu-gcc，历史方案是 distrobox 容器 `dev`）

### 手工打包 boot.img（不用 magiskboot 时）

**读 `references/bootimg-structure.md`，dtb 段是生死线。** 直接用仓库 `ci/pack_boot.py`（已内置 dtb 段恢复 + 自检），素材在 `ci/` 下。

### 刷机验证

- `fastboot flash boot <img>`；"系统被摧毁"警告本身无害（解锁 BL + 改 boot 的正常提示），**循环重启才是真失败**
- 进系统后用 KSU 管理器（v3.4.2）确认 root

### bootloop 排查

**读 `references/bootloop-debugging.md`。** 核心结论：ramoops 是旧日志没用，真实 panic 在 expdb 分区；先做镜像结构对比（参考历史对比维度），再抓 expdb。

## 最高优先级的坑（血泪总结，详细版在各 reference）

1. **boot.img v2 独立 dtb 段必须保留**：header 声明 163025B 板级 dtb（dtb_size@1648，dtb_addr 0x4bc80000），bootloader 在 kernel+ramdisk 之后页对齐处单独加载。只写 kernel+ramdisk 再填零 = 循环重启。这是两次打包翻车的同一条根因。
2. **kernel 用 Image.gz（无 dtb 尾）还是 Image.gz-dtb 均可**（TS9 实测 gz-dtb 尾巴也能开机），但独立 dtb 段两个都要在。
3. **版本串必须精确匹配** `4.19.325-cip137-st21-PoWeR`：构建时 `export LOCALVERSION=""`（轻量 tag、脏树、浅克隆都会让 setlocalversion 加 `+`，改变 vermagic）。
4. **KSU 构建参数**：`KSU_VERSION_OVERRIDE=33355 KSU_VERSION_TAG_OVERRIDE=v3.4.2`；UAPI 版本改 supercall.h 为 5（管理器 v3.4.2 要求）；禁用 kprobe 集成，只用 `CONFIG_KSU_MANUAL_HOOK=y`。
5. **内核 .gitignore 有 `.*` 和 `*.bin`/`*.gz`**：`.github/`、`ci/stock_*.bin`、`ci/stock_*.gz` 都要 `git add -f` 或白名单，否则 CI 静默缺文件。
6. **k68/k69 基座 defconfig 与 begonia 硬件差异巨大**（116 处），CI 配置直接用全量 `.work/.config`（`ci/begonia_ksu_base.config`）+ olddefconfig，不要 fragment 拼接。
7. **MTK 平台配对**：MT6785↔MT6359 PMIC（upmu_hw.h 就是 MT6359 寄存器表），MT6358 是 MT6768 的；配错必编译炸。
