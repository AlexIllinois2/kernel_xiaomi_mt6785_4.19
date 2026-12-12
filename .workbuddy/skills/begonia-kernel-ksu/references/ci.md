# GitHub CI 构建与发布

仓库：AlexIllinois2/kernel_xiaomi_mt6785_4.19（分支 `ksu-next`）。workflow：`.github/workflows/build-release.yml`。

## 触发与产物

- `git push github ksu-next`（普通提交不触发）+ `git tag -a vX.Y -m "..."` + `git push github vX.Y` → 触发构建。
- 构建成功 → softprops/action-gh-release@v2 发布同名 release，资产 `boot-ksu-next.img`（64MB）。
- 流程：ubuntu-24.04 → `apt install gcc-13-aarch64-linux-gnu` → symlink 成 `aarch64-linux-gnu-gcc` → `bash ci/build.sh`（olddefconfig + kernelrelease 防呆 + 编 Image.gz-dtb + pack_boot.py 打包）。

## 已踩过的 CI 坑（按翻车顺序）

1. **workflow 没入库不触发**：内核 `.gitignore` 的 `.*` 吞了 `.github/`，需加 `!.github` 白名单并确认 `git ls-files .github` 能看到 workflow 文件。
2. **平台键错误**：基座 defconfig 默认 `CONFIG_MTK_PLATFORM="mt6768"` / `CONFIG_MACH_MT6768=y` → 编错平台目录（cmdq/v3/mt6768 报错）。构建脚本要有平台键防呆校验。
3. **PMIC 寄存器炸**：MT6785 树里 upmu_hw.h 是 MT6359 寄存器表，配到 MT6358 声音驱动必炸（MT6358_* undeclared）+ gpu_bm 隐式声明 → 根因是 fragment 配置与真实硬件配置差 116 处，**放弃 fragment，直接提交全量 proven .config**（`ci/begonia_ksu_base.config`）。
4. **CI 素材被 .gitignore 吞**：`*.bin`/`*.gz` 吞掉 stock_header.bin / stock_ramdisk.gz / stock_dtb.bin → `git add -f`。
5. **版本串 `+`**：轻量 tag / 浅克隆 / 脏树使 setlocalversion 追加 `+` → build.sh 里 `export LOCALVERSION=""` + kernelrelease 防呆（必须精确等于 `4.19.325-cip137-st21-PoWeR`）。
6. **打包丢 dtb 段**：pack_boot.py 只写 kernel+ramdisk → 独立 dtb 段全零 → 刷机循环重启（详见 bootimg-structure.md）。

## 发布后验证（下载产物后）

```bash
python3 - <<'EOF'
import struct, zlib, re
d = open('boot-ksu-next.img','rb').read()
PAGE=2048
align=lambda n:(n+PAGE-1)//PAGE*PAGE
ksize, = struct.unpack_from('<I', d, 8); rsize, = struct.unpack_from('<I', d, 16)
img = zlib.decompress(d[PAGE:PAGE+ksize], 16+zlib.MAX_WBITS)
print(re.search(rb'Linux version [^\x00]{10,120}', img).group().decode())  # 版本串无 "+"
off = align(align(PAGE+ksize)+rsize)
print(d[off:off+4].hex())   # 应为 d00dfeed（独立 dtb 段在位）
EOF
```

## 版本历史

- v0.1：全量 .config 方案，构建成功但 bootloop（丢 dtb 段 + 版本串 `+`）
- v0.2：版本串修复，仍 bootloop（dtb 段问题还在）
- v0.3：dtb 段恢复，**验证可正常开机 + KSU root**
