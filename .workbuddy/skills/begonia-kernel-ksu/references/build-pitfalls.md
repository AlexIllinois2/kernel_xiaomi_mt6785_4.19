# 内核编译踩坑全集（MT6785 / 4.19 / gcc-13）

来源：2026-12-11 distrobox（ubuntu 24.04, gcc-13.3 aarch64）全量编译 + 2026-12-12 GitHub CI 移植。CI 脚本见仓库 `ci/build.sh`（已是修复后的最终形态）。

## 编译命令与关键参数

```bash
make O=out ARCH=arm64 CROSS_COMPILE=aarch64-linux-gnu- olddefconfig   # .config 先 cp ci/begonia_ksu_base.config
export KSU_VERSION_OVERRIDE=33355 KSU_VERSION_TAG_OVERRIDE=v3.4.2
export LOCALVERSION=""            # ★ 见"版本串"节
make O=out ... -j$(nproc) Image.gz-dtb
```

## 版本串（vermagic）

- 目标 release 串：`4.19.325-cip137-st21-PoWeR`（= Makefile 4.19.325 + localversion-cip `-cip137` + localversion-st `-st21` + CONFIG_LOCALVERSION `-PoWeR`）。
- **`export LOCALVERSION=""`（空也算已设置）可跳过 scripts/setlocalversion 的 git 检查**。否则：脏树、浅克隆、或 HEAD 不在 clean **annotated** tag 上都会追加 `+`（轻量 tag 也不行），UTS_RELEASE 变化 → vendor 模块 vermagic 不匹配风险。
- CI 加了防呆：`make -s kernelrelease` 必须精确等于目标串，否则构建失败。
- 排错经验：先怀疑版本串/vermagic，再查别的；验证方法 `strings Image | grep "Linux version"`。

## KSU 集成参数

- `CONFIG_KSU=y` + `CONFIG_KSU_MANUAL_HOOK=y`；禁用 KSU_KPROBES_HOOK / KSU_SYSCALL_TABLE_HOOK（4.19 非 GKI 上 kprobe 路线必崩，见 bootloop-debugging.md）。
- 版本必须显式给：`KSU_VERSION_OVERRIDE=33355 KSU_VERSION_TAG_OVERRIDE=v3.4.2`（legacy Kbuild 支持；浅克隆/无 git 元数据时 Kbuild fallback 到 v1，管理器判不支持）。
- 管理器签名 hash/size 在 Kbuild 有内置默认值（0x3e6 / 79e590...），与管理器 APK v3.4.2 匹配。
- UAPI 版本：`drivers/kernelsu/include/uapi/supercall.h` 的 `KERNEL_SU_UAPI_VERSION` 改为 5（管理器 v3.4.2 要求；legacy 本无 UAPI 概念，此值是管理器探测用）。
- KSU-Next legacy 源码结构：`kernel/` 下 `include/uapi` 是指向仓库根 `uapi/` 的软链，`git archive kernel` 会断链 → 要单独导出 `uapi/` 放到 `drivers/kernelsu/uapi` 并在 `include/` 里 `ln -sfn ../uapi uapi`。

## KSU 4.19 兼容补丁要点（非 GKI）

- selinux/sepolicy.c：4.19 policydb 用 flex_array（type_attr_map_array 等），add_type 要 flex_array_alloc/prealloc/put/get_ptr；4.x 不加锁就地修改，avtab 内部 GFP_KERNEL 不能持 spinlock。
- fs/namespace.c：补 4.19 版 `path_umount`（do_umount+mnt_want_write wrapper）与 `path_mount`，EXPORT_SYMBOL，必须放在 may_mount/do_umount/do_change_type 定义**之后**。
- app_profile.c：seccomp_filter_release → <5.9 用 put_seccomp_filter(fake)。
- seccomp_cache.c 空 stub；uapi mount.h 按 5.2 守卫；file_wrapper iopoll/remap_file_range 5.1 守卫；TWA_RESUME 5.9 守卫；minmax.h 5.10 守卫（version.h 先 include）。
- init.c 手动 hook 修复（TS7）：跳过 `ksu_ksud_init()`（input_event kprobe 在触摸 IRQ 上下文必崩，非核心功能）。

## MTK 厂商代码编译修复（非原厂工具链必踩，共 316 处 include + ~45 处代码修复）

- 几百处同目录头文件用尖括号 include → 批量引号化（316 个 `<本地.h>`→`"本地.h"`，101 种头文件）。
- `CONFIG_MTK_PLATFORM` 展开带引号（"mt6785"）→ Makefile 里 `-I` 需 `$(subst ",,$(CONFIG_MTK_PLATFORM))`（eccci/ppm_v3 等中招）。
- ccflags-y 不传子目录 → 需要 subdir-ccflags-y；但跨独立子 Makefile（eccci/hif 有自己的 Makefile）也不传 → 直接在各子 Makefile 加。
- cmdq/v3/mt6785 无 mdp：用 `-DMDP_DEF_FROM_CMDQ` + mdp_def.h 整体 #ifndef 包裹；mdp_engine.h 写兼容 wrapper（枚举与 mt6781 不一致，不能借用）。
- vpu/mt6785 无 vpu_dvfs.h → 从 mt6779 复制。
- trace 头（define_trace.h）需要 -I 到 trace 头所在目录（TRACE_INCLUDE_PATH 默认 "."）。
- 快速排错法：`make -k` 一次列出全部错误，别一个个试。

## 平台/PMIC 配对（编译炸的第一嫌疑）

- **MT6785 ↔ MT6359 PMIC**：mt-plat/mt6785/include/mach/upmu_hw.h 本身就是 MT6359 寄存器表；SND_SOC_MT6358 在 MT6785 上必炸（MT6358_* undeclared）。
- MT6768 ↔ MT6358。k68v1/k69v1_64_k419 基座 defconfig 默认 MT6768 → 会编错平台目录（cmdq/v3/mt6768）。
- 配置必须显式含：`CONFIG_MTK_PLATFORM="mt6785"`、`CONFIG_MACH_MT6785=y`。

## 配置策略

- k68/k69 基座 defconfig 与 begonia 实际硬件差异 116 处（UFS/PMIC/VOW/APUSYS/QOS_V2 等），**fragment 逐键补不可行**。
- 直接用全量 proven .config：仓库 `ci/begonia_ksu_base.config`（5508 行，来自 .work/.config）+ olddefconfig。
- 离线验证 config：借 `.work` 树 TRAE 留下的 `scripts/kconfig/conf` 二进制跑 olddefconfig（本机无 sudo 装 bison/flex）。

## CI 特有坑

- 内核 `.gitignore` 有 `.*`（吞 `.github/`）和 `*.bin`/`*.gz`（吞打包素材）→ 需要 `!.github` 白名单 + `git add -f ci/stock_*`。
- workflow 触发：push `v*` tag；tag 必须真的推上去了（`git push github <tag>`）。
- 工具链：ubuntu-24.04 + gcc-13-aarch64-linux-gnu（与 distrobox/gcc-13.3 一致，已验证可出能开机的内核）。
