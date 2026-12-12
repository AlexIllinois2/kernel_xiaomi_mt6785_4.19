# bootloop（循环重启）排查方法论

来源：2026-12-11 TS1~TS9 九轮刷机实战 + 2026-12-12 CI 镜像排查。现象统一是"系统被摧毁"提示 + 循环重启。

## 排查决策树

1. **"系统被摧毁"警告本身无害**（解锁 BL + 改 boot 的正常提示）。判断标准：警告后能否进系统。循环重启/卡住才是真失败。
2. **先做镜像结构对比**（不刷机就能查一半问题）：
   - 新镜像 vs 已知能开机的镜像（`axion/dist/boot_ts9_uapi5.img`）逐项比：header 字段、kernel 解压大小与 "Linux version" 串、dtb 尾内容、ramdisk 解压内容、★独立 dtb 段是否有内容（见 bootimg-structure.md）。
   - 历史案例：v0.1/v0.2 bootloop 根因 = 独立 dtb 段全零，纯对比即可发现，无需刷机。
   - 版本串差异（`+` 后缀）也是对比能发现的点。
3. **对比无果再抓 panic 日志**（下节）。

## 抓真实 panic 日志：expdb 分区（标准流程）

- **ramoops（`/sys/fs/pstore/console-ramoops`）是旧记录，无用**（曾拉到过 4.14 旧内核的 panic）。
- 真实 panic 在 MTK **expdb 分区**：20MB 环形缓冲，Marvell/MTK 完整 panic 栈在里面。
- 抓取流程：循环重启时先 `fastboot flash boot boot_ts2.img`（已知能开机）打断 → 等 `sys.boot_completed=1` → `adb reboot recovery` → `adb pull /dev/block/by-name/expdb`。
- 分析：`strings -a expdb | grep -aob 'PoWeR #N'` 按 build 号分段找本次内核的 panic。

## 历史 panic 案例库（MT6785 / KSU 集成）

| 案例 | 现象 | expdb 中的 fatal | 根因 | 修复 |
|---|---|---|---|---|
| TS3(#7)/TS5 | 开机早期重启 | `pc=(null)` 紧跟 `registered syscall hook for nr=48` | kprobe syscall dispatcher 在 4.19 注册完跳空指针 | 弃 kprobe，改 legacy 手动 hook |
| TS6(#8) | 能进锁屏但重启 | `irq/167-NVT-ts`（触摸 IRQ 线程）pc/lr/sp 全 0, bad PC value | `ksu_ksud_init()` 的 input_event kprobe 在触摸 IRQ 上下文踩坏栈 | init.c 不调 `ksu_ksud_init()`（TS7） |
| TS1/TS2 | 正常开机但管理器"未集成" | 无 panic | `.config` 里 `CONFIG_KSU` 被诊断时关掉没恢复，根本没编进去 | 校验 vmlinux 符号 `__initcall_kernelsu_init7s`、Image 里 "welcome to KernelSU" |
| CI v0.1/v0.2 | 开机即循环重启 | （未抓，结构对比定位）| 打包丢了 v2 独立 dtb 段（全零）| pack 脚本补回 dtb 段 |
| 首次手工打包 | 同上 | （同上）| 同上（12-11 已踩过一次）| 换 magiskboot repack |

## 通用校验清单（刷机前过一遍）

1. Image 里有 "welcome to KernelSU version 33355" 字符串；vmlinux 有 KSU init 符号。
2. 版本串精确 = `4.19.325-cip137-st21-PoWeR`（无 `+`）。
3. 打包自检通过：gzip 解压正常、ramdisk 内容对、★独立 dtb 段在位（魔数 d00dfeed）。
4. 留一个已知能开机的 boot 镜像随时可刷回来（当前是 `axion/dist/boot_ts9_uapi5.img` 或 `boot_v02_dtbfix.img`）。
