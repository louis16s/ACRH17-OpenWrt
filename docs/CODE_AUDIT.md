# 代码与固件审查

## 2026-12-30 · 双版本内存和启动检查

本次检查覆盖项目维护的配置、启动和升级脚本、UU 插件、LuCI 页面、诊断工具、打包与发布流程。活动分支为 `codex/openwrt-24.10` 和 `codex/immortalwrt-24.10`。

从[快速打包 #6](https://github.com/louis16s/ACRH17-OpenWrt/actions/runs/52561969181)的两个已发布镜像中取出各自的 ARM 用户空间和程序，分别在 256 MiB、双核、仅回环网络的 QEMU 环境中运行新旧脚本。使用独立 Linux 测试内核和模拟的网络、无线配置。表中数据来自隔离测试，各项衡量对象不同，不能相加推算整机可用内存。

| 测量对象 | 原值 | 修改后 | 测量方法 |
| --- | ---: | ---: | --- |
| 两版 UU 启动准备阶段的内存盘 | 5688 KiB | 4 KiB | 执行 `prepare` 后，启动二进制前读取 `du -sk /tmp/uu` |
| OpenWrt 的 dnsmasq 匿名内存 | 196 KiB | 104 KiB | 同一程序空载，缓存从 1000 调到 256，读取 `smaps_rollup` 中的 Anonymous |
| ImmortalWrt 的 dnsmasq 匿名内存 | 1204 KiB | 228 KiB | 同上，缓存从 8000 调到 256 |
| 两版 UU 云端状态查询的 Lua 进程峰值 | 约 5 MiB | 约 1 MiB | 两张模拟 TCP 表各 5000 行，最后一行命中，用独立 Lua 5.1 进程读取 `VmHWM` |

- **UU** 用链接代替三份可执行文件副本。实际运行仍需程序页和工作内存。验证了启动、本地 API、修改日志级别、禁用、重新启用和停止。检查进程时核对实际程序路径，避免把同名启动脚本或残留守护进程当成主进程。
- **升级** 用固件自带的 `sysupgrade -l` 检查只读行为，再用 `sysupgrade -b` 创建备份，解包比对刚更新的三个绑定文件。旧版固件执行升级时仍使用旧版备份脚本。
- **LuCI** 逐行读取 TCP 表，检测到匹配的套接字即关闭文件。用真实回环连接检查端口、状态和进程归属，用两版原生模板解析器检查仪表盘与按需读取的日志。日志上限为 80 行和 16 KiB。
- **启动** 首次配置完成后由 rc.d 启动服务，去掉提前启动和重复重载。两版 SmartDNS 各生成一条 UDP 和 TCP 回环监听。端口和启用状态不变时，重启不再重写配置文件。保留配置测试确认自定义缓存大小不变。
- **构建** 快速打包兼容性检查纳入补丁文件。完整编译和快速打包都解包核对项目文件。两版旧镜像均通过对应原始源码的比对，用本次修改后的源码比对时均检测到旧启动脚本。本次改动需要完整编译以更新软件包和快速打包基线。

本轮没有刷写实机。实际吞吐量、家庭或校园网下的内存曲线、无线驱动、UU 云端绑定和远程唤醒仍需在路由器上验证。

## 2026-09-12 · 历史审查

以下记录及历史产物对应当时的四变体矩阵。独立的 Single WAN 版本已退出活动构建。

范围：四个变体分支的项目代码、配置、补丁、工作流和测试；固定上游中与设备、
UA3F、mwan3、SmartDNS、TurboACC 直接相关的实现。并非逐行审查整个 Linux/OpenWrt。
远端新增的 `63167e2`（旧 Argon 主题补丁断言及测试）已合并，保留四个发行版/单双 WAN 差异。

## 已完成产物核对

检查对象：[完整构建 34676435773](https://github.com/louis16s/ACRH17-OpenWrt/actions/runs/34676435773)，
[Release](https://github.com/louis16s/ACRH17-OpenWrt/releases/tag/build-34676435773)。
这是此次新修复之前的成功产物，不能用它证明新修复已进入固件。

| 变体 | sysupgrade 字节数 | 包数量 | 项目提交 |
| --- | ---: | ---: | --- |
| immortalwrt-campus | 18,146,362 | 304 | `9edb0d9e52ba` |
| immortalwrt-singlewan | 18,136,122 | 298 | `2e518e9f1c01` |
| openwrt-campus | 16,159,798 | 258 | `63167e273685` |
| openwrt-singlewan | 16,129,078 | 252 | `62d95491ed4c` |

- 四个 `.bin` 的实际 SHA-256 同时匹配 Release 的 digest 和 artifact 的 `sha256sums`。
- 四个 initramfs 的哈希通过，FIT 文件头正确；sysupgrade 的设备目录、CONTROL、kernel、root 成员正常，root 为 SquashFS。
- 镜像均小于设备定义的 20,439,364 字节上限。
- 包清单包含全部请求包；每个镜像仅有 mbedTLS 的 libustream 提供者。
- 双 WAN 为 mwan3 + legacy iptables/ip6tables；单 WAN 无 mwan3 和 legacy 前端，UA3F 的依赖带入 iptables-nft。
- 在四个实际 rootfs 中确认 SmartDNS 支持此次使用的绑定设备和缓存选项。

完整哈希记录见 [artifact-audit-34676435773.json](artifact-audit-34676435773.json)。

## 修复的问题

| 严重度 | 问题与影响 | 修复 |
| --- | --- | --- |
| 高 | sysupgrade 重新安装 uci-defaults，原逻辑重设 root 密码、LAN/Wi-Fi 并禁用服务 | 持久初始化标记；旧安装通过已配置 root 密码识别，保留已有设置 |
| 高 | 上一条的持久标记把「禁用服务」一并跳过：`/etc/rc.d` 不在任何 keep.d 条目中，且 `nand_do_upgrade` 会删除并重建 rootfs_data，因此 `disable` 在每次升级后失效，watchcat 复活后以 8.8.8.8 每 6 小时探测、失败即强制重启 | 将 watchcat、ddns、mwan3 的 `disable` 移到幂等守卫之前，使其在每次升级后重新生效，并加回归测试锁定位置 |
| 高 | UA3F NFQUEUE 读取完整 ct mark，并在 verdict 中覆盖 mwan3 高位，导致分类/选路失效 | UA3F 只比较低 16 位，所有更新保留高位；覆盖 skip/cache/modified 等返回路径 |
| 高 | 辅助 NFQUEUE、desync、netlink、sidecar 和 iptables 回退规则未完整遵守 mark 掩码 | 同步修复比较及赋值；TPROXY 路由优先级 100 和掩码保持一致 |
| 高 | UI 可重新启用 TurboACC 流卸载，与 UA3F/策略路由冲突 | UA3F 或已启用 mwan3 存在时，TurboACC 有效配置关闭软件/硬件/SFE 卸载 |
| 中 | 网络自行恢复后页面仍显示旧失败状态 | 成功探测刷新联网状态；探测固定 IPv4，curl 禁用隐式 curlrc 配置 |
| 中 | LuCI 多次点击共同改写 action 文件，后台继承请求描述符 | 独立操作锁及标准输入输出脱离请求；状态页按页读取一次文件/UCI/WAN 状态，减少 fork |
| 中 | 快速构建不按输入变体检出，且用 workflow 名称比较实际 run-name，错误拒绝成功基线 | 按变体检出；用 workflow 路径、成功状态及源码/包/补丁指纹检查基线 |
| 中 | Kconfig 校验忽略 ImageBuilder、ccache、语言及 INCLUDE 开关 | 所有显式 `=y` 和包排除项均必须成立 |
| 中 | 构建用 find -exec luac，单文件语法失败未必传递为 find 失败 | 统一 Python 校验器，逐文件检查退出码并运行回归测试 |
| 中 | 镜像验证只查存在和体积、manifest 用不明确 glob | 增加哈希、FIT/tar/SquashFS 结构；明确选设备 manifest，检查 SSL 提供者冲突 |
| 中 | 四个 job 分别检出移动分支，Release tag 未固定触发提交 | 启动时一次解析四个 SHA；按 SHA 检出；Release 固定 target 并附带 SHA-256 文件 |
| 低 | TurboACC 启停无 DNS 配置改动却多次重启 dnsmasq | 移除多余 DNS 重启，保留防火墙更新；并针对上游两处缩进形态（双 tab ×2、单 tab ×1）与三个 `DNSMASQ` 词串加断言，pin 升级后不再匹配时立即失败而非静默失效 |
| 低 | SmartDNS 缺少明确的设备监听和内存预算 | 新安装只绑定回环设备，1024 条缓存且不持久写盘；保留 dnsmasq 53 / SmartDNS 6053 分工 |
| 低 | p910nd 热插拔脚本把 `/opt/p910nd_drivers` 追加到 `/etc/sysupgrade.conf`，但该文件本身不在任何 keep.d 条目中，首次升级即被清空，打印机驱动 blob 会在第二次升级时丢失 | 在 `files/lib/upgrade/keep.d/acrh17` 中直接保留该目录，并加回归测试锁定 |
| 中 | `fast-image.yml` 的 `make image \| tee` 未启用 `pipefail`，`tee` 的 0 掩盖编译失败，验证步骤对上一次的完整产物照常通过，任务错误变绿，失败只留在日志里 | 该步骤补 `set -o pipefail`，与 `build.yml` 四处管道步骤保持一致 |
| 低 | Release 由 `gh release create` 先建记录再逐条上传资产，上传失败或被新提交取消会留下可见的残缺 release，同一 run 重跑还会撞上上次留下的 tag | 上传前清理同名残留，改为 draft 创建、资产齐备后再 publish |
| 低 | ShellCheck 有两处残留告警：`prepare.sh` 的 `CDPATH= cd` 被误判为赋值笔误（SC1007），`routing-netns.sh` 的重试变量由 `seq` 展开、既被判未使用（SC2034）又在 zsh 下只迭代一次 | 前者加定向 disable 注释并说明空格用途，后者改为算术 `for` 循环，bash 与 zsh 下都迭代 20 次 |

保留当前源码锁、无线驱动、设备树和分区布局。BBR 主要影响路由器自身终结的 TCP，
不能据此承诺转发速度提升；此次没有缺乏实测依据的频率、缓冲区或硬件卸载调整。

## 验证与边界

本地验证包括 shell/Lua 语法、actionlint、ShellCheck、真实 HTTP 编码与响应、
SSL 冲突及上游补丁回归测试；第二轮补充了密码回退状态机、陈旧判决、中断恢复、
退出码分级、非 ASCII 掩码和 shell 变量名扫描。固定 UA3F 已完成 ARMv7 交叉编译。
Linux 集成测试包含 Go 层连接标记测试和两个 network namespace WAN 的实际透明 HTTP 重写。
最终代码的 [Linux 验证 34683557944](https://github.com/louis16s/ACRH17-OpenWrt/actions/runs/34683557944)
已成功：35 项项目回归测试、Go NFQUEUE 标记测试、UA3F Linux 编译和双 WAN 透明重写均通过。
矩阵构建现在以此集成测试成功作为编译前置条件。

- 源码与离线镜像验证不能保证未知 OpBoot 版本的首次刷入兼容性；不绕过设备检查，不修改校准/引导分区。
- TPROXY 建立新的上游连接；这里验证的是两个出口的默认策略切换，未验证所有按 LAN 客户端源地址配置的 mwan3 规则都会传递到代理连接。
- 全新安装保留仓库既有的 `password` 管理/无线默认密码；部署时须修改，保留配置升级不再重置密码。
- 升级保护保留已有配置，因此新增 SmartDNS 默认值等只用于新安装；现有安装可在 LuCI 中按需调整。
