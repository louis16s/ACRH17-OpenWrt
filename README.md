# ASUS RT-ACRH17 · OpenWrt 24.10

面向 OpBoot 的第一版固件构建项目。使用官方 `ipq40xx/generic` →
`asus_rt-ac42u` 定义，OpenWrt 分支为 `openwrt-24.10`。
OpenWrt、packages、LuCI、routing 和 UA3F 的提交固定在 `sources.env`。

## 功能与体积

| 功能 | 包 / 实现 |
| --- | --- |
| LuCI HTTPS、中文、Argon Dark 主题 | `luci-ssl`、`luci-app-package-manager`、`luci-theme-argon`、`LUCI_LANG_zh_Hans` |
| UA3F 图形管理 | UA3F v3.7.0的 `ua3f` 包自带 Lua LuCI，锁定官方最新提交 `e464514ab313...`；保留 `luci-compat`，首次启动即启用 |
| 网易 UU 远程开机 / 游戏加速 | 官方预编译 armv7 插件（静态链接、不经交叉编译）、单 procd 服务、Lua LuCI 管理页 |
| 双 WAN | `mwan3`、`luci-app-mwan3`、legacy iptables/ip6tables、ipset；系统防火墙为 firewall4 |
| Android / USB 网卡 / F50 | RNDIS、CDC Ethernet、CDC NCM 驱动 |
| MBIM 备用支持 | `kmod-usb-net-cdc-mbim`、`umbim`、`luci-proto-mbim`，自动带入 WDM |
| USB 打印 | `kmod-usb-printer`、`p910nd`、`luci-app-p910nd` |
| 内存与 TCP | BBR、FQ（24.10 的 `kmod-sched`）、64 MiB zram 逻辑容量 |
| 时间与 DNS | UTC+8（Asia/Shanghai）、阿里/腾讯/公共 NTP、SmartDNS 与 LuCI 管理页（本地 6053 端口） |
| 维护工具 | watchcat、LuCI 命令、irqbalance、DDNS、TurboACC；watchcat 与 DDNS 默认关闭，升级后保持关闭 |

256 MB RAM 是运行预算；128 MB Flash 并非全部可供镜像使用。
官方设备定义的 `IMAGE_SIZE` 为 **20,439,364 bytes（约 19.5 MiB）**。
工作流同时检查镜像存在、大小和完整包清单。

项目不安装 Clash、AdGuard Home、Samba、Docker；不修改设备树或分区布局。
不修改或制作 ART、EEPROM、Factory、calibration、Bootloader 分区内容。

首次启动默认 LAN 为 `192.168.5.1`，管理用户为 `root`，密码直接设为
`password`。无线监管域默认设为澳大利亚（AU）。首次启动会同时启用两个无线
网络，SSID 分别为 `ACRH17-2.4G` 与 `ACRH17-5G`。
两个无线网络默认使用 WPA2-PSK，密码为 `password`。

默认主机名为 `DESKTOP-ACRH17`，以 Windows 电脑风格出现在 DHCP、局域网
设备列表和部分上游网络记录中。系统时区为 UTC+8（`Asia/Shanghai`，POSIX
时区字符串为 `CST-8`）。

无线保持标准 OpenWrt 24.10 配置，不强制 160 MHz，也不修改校准、ART、EEPROM
或其他无线相关受保护分区。

默认 LuCI 使用 Argon Dark，页脚包含作者链接：[番鼠大王](https://530555.xyz)。

## 构建和验证

推送默认分支 `codex/openwrt-24.10` 或手动运行 `RT-ACRH17 Firmware Matrix`：

1. 安装 Ubuntu 24.04 构建工具，运行 HTTP 行为测试和 Lua / shell 语法检查。
2. 获取固定提交，加入自定义包和 UA3F 构建 / 多 WAN 集成补丁。
3. `make defconfig` 后强制检查每个请求的功能；未知包名导致失败。
4. `make download`，从源码编译工具链、内核和软件包。
5. 并行编译失败时原地 `make -j1 V=s`，保存两份完整日志。
6. 检查两种设备镜像和成品 manifest，再上传固件与日志。

Actions 页面：<https://github.com/louis16s/ACRH17-OpenWrt/actions>

固件 artifact 内包含镜像、`sha256sums`、manifest、完整配置、diffconfig、
上游提交锁、编译时写入的 `version.txt` 和本项目 commit。日志在单独的
`build-logs-*` artifact 中。
源码构建结果与真实路由器上的启动、无线、USB 和校园认证测试应分别验收。

固件版本号以**本次编译的开始时间**为准。`resolve` 作业在 run 开始时取一次
UTC+8 时间戳（`YYYYMMDD-HHMM`），追加到上游 `include/version.mk` 的默认版本号
之后，例如 `24.10-SNAPSHOT-20260913-2359`；三个活动变体共用同一个时间戳，
便于把一次 Release 里的三份镜像认作同一批。`CONFIG_VERSION_CODE` 写入对应变体
的短提交号，因此在设备上 `cat /etc/openwrt_release` 可以同时看到批次和具体来源。
这两个值是 make 变量而非 kconfig 符号，会作为命令行参数传给 `make`，而不是写进
`.config`——`make defconfig` 会把无法识别的符号从 `.config` 中清掉。
上游改动 `version.mk` 的默认值写法时，`scripts/firmware-version.py` 的断言会
直接让构建失败，而不是静默生成一个没有意义的版本号。

## OpBoot 首次测试与后续升级

| 文件后缀 | 用途 |
| --- | --- |
| `asus_rt-ac42u-initramfs-uImage.itb` | **仅在 OpBoot 明确支持 FIT/initramfs 的 RAM 加载启动时**，用于首次临时启动测试 |
| `asus_rt-ac42u-squashfs-sysupgrade.bin` | 已经正常运行该设备 OpenWrt 之后，用于 LuCI / sysupgrade 标准升级 |

尚未获得这台机器的 OpBoot 版本、镜像接收格式或实际分区布局。
因此不能保证它的网页“固件上传”按钮支持 RAM 测试，也不能把 initramfs
当成可永久安装镜像。若页面没有明确的 RAM 启动功能，应先核实 OpBoot
文档和设备现状，再选择启动方法。

首次测试先使用网线，逐项验证设备型号、LAN/WAN、LuCI、两张无线网卡、
USB 枚举、认证、双 WAN 切换和打印。旧 swconfig 配置不能直接迁移至
24.10 的 DSA；大版本迁移应重新配置网络。

上游升级检查可能因残留的 ASUS `jffs2` UBI 卷而拒绝安装。
本项目不会自动处理该布局；遇到拒绝时停止安装并核实固件存储布局。
不得绕过镜像兼容检查，也不得写入上述受保护分区。

## USB WAN / F50 / Android

插入数据线并在手机或 F50 上启用 USB 网络共享。通过 SSH 只读检查：

```sh
lsusb
ip -br link
dmesg | grep -Ei 'rndis|cdc|ncm|mbim|usb'
```

在 LuCI「网络 → 接口」创建 `usbwan`，选择实际枚举的网卡设备并使用 DHCP
客户端；不要固定假定它一定叫 `usb0`。将它加入已有 WAN 防火墙区域，
确认该区域开启 masquerading，并设置与主 WAN 不同的接口 metric。

若设备枚举为 MBIM 且存在 `/dev/cdc-wdm*`，使用 LuCI MBIM 协议并填写实际
APN / SIM 参数。CDC NCM 网卡共享通常直接使用 DHCP；需要 AT 命令拨号的
其他 NCM 调制解调器不等同于手机/F50 的 USB 网络共享模式。

F50 各固件的 USB 模式、供电和线材会影响识别。本版不发送未知的 USB
mode-switch 指令。路由器只有一个 USB 端口；同时连接 F50 与打印机通常
需要供电充足的 USB Hub。

## mwan3 与 UA3F

先分别验证校园 WAN 与 USB WAN，再在 mwan3 中建立对应的接口、成员和策略。
首版建议主 WAN 优先、USB 备用，测试拔线、恢复和 DNS。mwan3 安装后默认未
启用自启动，完成真实上联配置后再启用服务。

首次启动会把 `wan`、`wanb` 映射到 `mwan3` 中已经存在的逻辑接口，并使用
`223.5.5.5`、`119.29.29.29`、`114.114.114.114` 作为 IPv4 探测目标，要求
至少两个目标成功、连续失败 3 次才判定掉线。校园网若屏蔽公共 DNS，应把
在 LuCI 的对应 mwan3 接口中填写学校网关或可访问的校内 DNS 与公共 DNS。
`/etc/config/acrh17` 的 `mwan3_probe_ip` 列表仅作为首次启动模板，修改它再重启 mwan3
不会自动同步；运行期间应直接修改 mwan3 的 `track_ip`。`wan2`、`usbwan` 只作为可配置映射
保留，不会凭空创建上联；在 LuCI 中建立实际接口后，再将它加入 mwan3 的成员
和策略。mwan3 的 `wan6` / `wanb6` 跟踪默认关闭，主 WAN 的原生 IPv6 仍可用。

UA3F 在「服务 → UA3F」，保持完整上游 LuCI 界面，首次启动默认启用。
`sources.env` 锁定 UA3F v3.7.0 的发布提交。
它在本镜像中可使用 nftables TPROXY；对应 tproxy / queue 内核模块已包含。
构建补丁补齐 `luci-base/host` 的 po2lmo 依赖和 Build/Prepare 目录创建。

UA 改写只覆盖**明文 HTTP**。UA3F 不做 TLS 中间人，读不到 HTTPS 请求里的
User-Agent，所以浏览器和绝大多数站点（全 HTTPS）看到的仍是真实 UA；
用 `curl http://httpbin.org/user-agent` 能验证改写生效，换成 `https://`
则原样透传。这不是故障，是设计边界——要改写 HTTPS 必须让 UA3F 持有证书。
排查时先确认测试走的是 80 端口，否则很容易误判为「UA3F 失效」。

首次启动默认开启 L3 重写中的 TTL 与 TCP 时间戳两项（`l3_rewrite_ttl=1`、
`l3_rewrite_ttl_value=64`、`l3_rewrite_tcpts=1`）。二者只作用于 SYN——
nft 规则仅把 `tcp flags syn` 送进 NFQUEUE——所以数据面没有逐包开销。
把 TTL 钉在 64 是为了让转发流量看起来来自一跳之外的 Linux 主机：不钉的话
路由器递减后客户端指纹会露出来（Windows 客户端到达时是 127）。
其余项刻意保持关闭：`ipid` 在现代 Linux 上是空操作却仍要逐包过队列；
`tcpwin` 宣告 65535 本身就是个显眼指纹；`block_quic` 在没有中间人的前提下
没有收益且会打断 HTTP/3；`bpf_offload` 需要 `kmod-sched-bpf`，本镜像未包含。
随时可在「服务 → UA3F → L3 重写」逐项关闭验证。

UA3F 原始 TPROXY 标记 `0x1c9` 与 mwan3 默认 `0x3f00` 掩码有交集。
本项目把 mwan3 掩码设为 `0x3f000000`，并对 UA3F 的 nft TPROXY/REDIRECT
标记比较使用低 16 位；TPROXY 本地交付的策略路由使用优先级 100 与
`0xffff` 掩码，先于 mwan3 的上联路由。补丁保存在
`scripts/patch-ua3f-mwan3.py`，上游升级时必须复审。

该组合需要实机验证。NFQUEUE 模式及高级连接标记重写未经过双 WAN 联合
验证；开启这些功能前应单独验证。透明代理产生的新上游连接来自路由器，
按 LAN 客户端源地址制定的 mwan3 策略不一定继续适用。

## UU 加速器（网易 UU 插件）

「服务 → UU 加速器」是网易 UU 插件的管理页。插件是官方 `openwrt-arm` 通道的
预编译二进制（v14.10.6，静态 ELF32 ARM，不需要交叉编译），固件侧只解决三件事：
装到哪、身份存哪、谁来拉起。

| 路径 | 内容 |
| --- | --- |
| `/usr/lib/uu/` | 只读区（squashfs）：`uuplugin`、`xuplugin-guardian`、`xtables-nft-multi`、`uu.conf` |
| `/tmp/uu/` | 运行目录（tmpfs）：启动时从只读区复制，插件以 cwd 定位配置与身份文件 |
| `/etc/uu/id/` | 身份持久层（0700）：`.sn`、`.uuplugin_uuid`、`activate_status` |

运行目录必须是 `/tmp/uu`：插件以 cwd 为基准读写 `uu.conf` 与身份文件，并把
`activate_status` 写成绝对路径 `/tmp/uu/activate_status`。跑在只读区会写失败，
直接 cwd 到 overlay 会让这个闭源进程持续写 flash。

身份也不能只放 `/tmp`：tmpfs 清空后插件会重新生成身份，云端把它当成新设备，
App 里就必须重绑。所以启动时从 `/etc/uu/id` 回填，停机时回写。`/etc` 不在
sysupgrade 的默认保留清单里，包内因此另装了 `/lib/upgrade/keep.d/uuplugin`
列出 `/etc/uu`——少了这一条，每次升级都会丢掉绑定。

下载地址把版本号写进路径（`/v14.10.6/uu.tar.gz`），并用 `PKG_HASH`（整包 sha256）
校验内容：上游发新版只会让构建取不到或校验失败，不会悄悄换掉镜像里的插件。插件随
固件冻结、不做运行时自更新，云侧协议变更需要重新出固件。

页面顶部是六项实际取值：进程、云端通道、本地 API、设备序列号、激活状态、插件版本。
云端通道的判据与 `netstat | grep :16000` 是同一条——连接处于 ESTABLISHED，且这条
socket 的 inode 在 `uuplugin` 或 `xuplugin-guardian` 的 fd 里；只按端口判断，会在
别的进程恰好连上 16000 时报「已连接」。本地 API（`127.0.0.1:16363`）连得上说明
进程在服务，它返回的 sn 还会与页面显示的身份比对。「未连接」只表示控制通道不在，
不等于进程停止。插件自建的 6 张 `XU_ACC_MAIN_*` 表只在实际下发加速规则时出现，
平时 0 张是正常的。

显示「未连接」而进程仍在运行时，先看 UA3F：本机出站 TCP 被 TPROXY 接管，UA3F
进程挂掉而规则残留会把插件的 :16000 一起黑洞掉，排障顺序是 UA3F 状态 →
`:16000` 归属进程 → 插件自身。

第一次使用在手机 App 里添加并绑定路由器；绑定关系由插件自己维护，页面只读。
换固件时保住既有绑定，先停插件，把旧固件的身份三件套写回 `/etc/uu/id` 再启动：

```sh
/etc/init.d/uuplugin stop
scp ./uu-id/* root@192.168.5.1:/etc/uu/id/
/etc/init.d/uuplugin start
curl -s http://127.0.0.1:16363/router      # sn 应与迁移前一致
```

不做迁移的话，在 App 里删掉设备重新添加即可，代价约一分钟。

镜像增量约 2.0 MB（三个二进制 xz 后共 2,001,200 字节；sysupgrade 镜像此前
15.7 MB，设备 `IMAGE_SIZE` 上限 20,439,364 字节），余量约 2.7 MB。
包依赖 `ca-bundle`（插件访问云端 443）、`luci-compat` 与 `luci-lib-nixio`（页面），
并用 `@arm` 限定目标架构。内核侧需要 `NF_TABLES`（含 nat/mangle/filter）与
`CONFIG_NF_CONNTRACK_PROCFS`，ImmortalWrt 24.10 默认已满足；加速走
「DNS 指向假 IP + DNAT 到本地端口」，不需要 `kmod-tun`。

### 不用它的时候

`uuplugin.main.enabled=0`（或页面上的「启用插件」开关关掉）时，`start_service`
只写一行日志就返回：procd 不起实例，不复制 6.5 MB 的二进制，也不建任何 nft 表。
`stop_service` 在保存身份之后会把 `/tmp/uu` 整个删掉——那是 tmpfs 里的三份二进制
副本，约 6.5 MB 内存，服务停着的时候没有理由继续占着；`/etc/uu/id` 里那三个小文件
留着，否则下次得在 App 里重新绑定。彻底不用就 `opkg remove uuplugin`，只读区的
2.5 MB 也一起收回去。

以下三点只能刷机后确认：只读区文件复制到 `/tmp/uu` 后能否正常 fork/exec 同目录的
守护进程与 `xtables-nft-multi`；`save_id` 在 `reboot` 与 `sysupgrade` 路径上是否真的
执行；`log_level=debug` 的实际效果（闭源程序只暴露这一个日志开关，页面只把它写进
运行副本，包内 `uu.conf` 不动）。LuCI 页面本身没有在真机上渲染过；模板编译、
脚本语法与模板-模型的字段约定由 `tests/test_uuplugin.py` 在 CI 里核对。

## USB 打印

在「服务 → p910nd」选择 `/dev/usb/lp0`（以实际设备为准），端口 `0`
对应 TCP 9100。默认保持关闭，连接并配置打印机后启用。
建议把监听地址设置为实际 LAN IP；WAN 区域保持默认拒绝入站，
不要添加公网 9100 放行规则。

客户端使用 RAW / AppSocket 9100 并安装该打印机的厂商驱动。
p910nd 不提供渲染驱动，也不保证所有仅支持专有协议的打印机可用。
若双向模式导致异常，可在 LuCI 切换该选项后重新测试。

## 维护命令和自动恢复


「系统 → 自定义命令」预置重启 UA3F、重拨 UCI 中配置的 USB WAN、重启 p910nd、
查看 USB 设备及查看 USB 网络驱动状态。USB WAN 默认逻辑接口名为 `usbwan`，
可通过 `acrh17.settings.usbwan_interface` 调整；命令不会重启校园 WAN。

watchcat 已编译但默认关闭，也没有预置实例。升级保留配置时禁用状态会被重新
应用（`/etc/rc.d` 不在任何保留清单内，重建 rootfs 会让它复位），不会意外
启用。建议仅为校园主 WAN 建立一个检测实例，并将断线动作设置为重启该网络
接口。检测目标使用学校可访问的稳定
IP 或 URL；不要把 Google、Cloudflare 等作为校园网络唯一检测目标。需要监测
F50 时另建 USB WAN 实例，不要默认同时运行多个实例。

DDNS 页面和脚本已编译但默认关闭，不包含服务商、域名或账号。irqbalance 已
启用并使用包自带的 procd/init 服务，适合 IPQ4019 的四核 CPU，不额外创建
守护脚本。TurboACC 默认启用 BBR，软件和硬件 flow offloading、Shortcut-FE
与 FullCone 均关闭。校园认证 / UA3F / mwan3 模式保持这个设置；只有在纯 NAT
高吞吐场景下，才建议临时在 LuCI 中单独开启软件卸载并逐项验证，硬件卸载不作为
默认方案。

## BBR 与 zram

```sh
sysctl net.ipv4.tcp_congestion_control net.core.default_qdisc
cat /proc/swaps
/etc/init.d/zram status
```

BBR 调节路由器自身终止或发起的 TCP（包括代理连接），不会替换纯转发
客户端的拥塞控制算法。64 MiB zram 是压缩交换设备的逻辑容量，实际压缩
页仍消耗 RAM；它不写 Flash。UA3F 的实际内存占用需在并发负载下测量。

## 默认网络、NTP 和 SmartDNS

校园 WAN 使用 OpenWrt 原生 DHCPv6 客户端，LAN 通过 RA 宣告上游委派的前缀。IPv6 走主校园出口，mwan3 继续管理 IPv4。上游没有委派前缀时，LAN 的公网 IPv6 需要校园网侧提供支持。

LAN 地址为 `192.168.5.1`。SmartDNS 监听本机 `6053`，dnsmasq 优先将 DNS
请求转发到该端口，同时保留腾讯 DNSPod 和阿里 DNS 的直连 IPv4 回退；SmartDNS
停止、尚未启动或上游全部失败时，dnsmasq 仍可直接解析。上游服务器和监听端口
可通过 LuCI「服务 → SmartDNS」或 `/etc/config/smartdns` 调整。该 LuCI 应用
来自固定的 OpenWrt 24.10 LuCI 提交，不依赖额外第三方 feed。`prefetch` 与
`serve_expired` 保持可选，建议先观察校园 DNS 对过期缓存的接受情况，再按需启用，
不默认增大缓存。
默认 SmartDNS 上游为腾讯 DNSPod（`119.29.29.29`、`119.28.28.28`）和阿里
DNS（`223.5.5.5`、`223.6.6.6`）；SmartDNS 会在可用上游中选择响应更快的
结果。默认 NTP 为阿里云、腾讯云和 `pool.ntp.org`。

## 默认启用的 UA3F

UA3F 在首次启动时已启用并设为开机启动，默认使用上游 `TPROXY` 与 `FFF`
User-Agent 重写规则。若校园认证、银行、流媒体或某个站点出现异常，可先在
LuCI「服务 → UA3F」关闭验证，再按目标域名细化规则。

## 无线性能分支审查

RT-ACRH17 的 5 GHz 使用 QCA9984，官方 OpenWrt 24.10 设备定义使用
`ath10k-ct` 与该型号专用 BDF。未发现能在此设备上复现、同时保留 OpenWrt
24.10、UA3F 和 mwan3 的更高性能维护分支。部分 QSDK/NSS fork 面向 IPQ807x
和 IPQ6018，不适用于本机的 IPQ4019；以其他设备的 `ath10k` 非 CT 固件
替换本机固件可能失去 RT-AC42U 专用 BDF，不能作为默认镜像方案。

## 审查依据

- [OpenWrt 官方设备定义](https://github.com/openwrt/openwrt/blob/a1ea57bd050c172fdc2b851824ebd9782aafb055/target/linux/ipq40xx/image/generic.mk)
- [OpenWrt 24.10 USB 模块定义](https://github.com/openwrt/openwrt/blob/a1ea57bd050c172fdc2b851824ebd9782aafb055/package/kernel/linux/modules/usb.mk)
- [mwan3 包和源代码](https://github.com/openwrt/packages/tree/4b4b1f5af9d7aec892ec9148aaccd88590d83982/net/mwan3)
- [p910nd 包和默认配置](https://github.com/openwrt/packages/tree/4b4b1f5af9d7aec892ec9148aaccd88590d83982/net/p910nd)
- [UA3F v3.7.0 正式 Release](https://github.com/SunBK201/UA3F/releases/tag/v3.7.0)
- [UA3F 锁定提交 e464514](https://github.com/SunBK201/UA3F/commit/e464514ab313e3afe308881d7e5732a5baf41ce2)

## 构建提速与稳定性

完整构建使用一个矩阵 run，在同一次 Actions 中并行编译 OpenWrt Campus、ImmortalWrt
Campus 和 ImmortalWrt Single WAN 三个活动变体；默认分支的提交会取消旧的矩阵 run，
避免批量同步变体分支时重复占用 runner。每个变体的固件和日志使用
`RT-ACRH17-<variant>-<run_id>` 命名。其他变体分支仍可在 Actions 中手动触发同一矩阵。
纯 Markdown 修改不触发完整编译。下载目录与 ccache 分开缓存；ccache 通过
`CONFIG_DEVEL=y`/`CONFIG_CCACHE=y` 真正接入编译器，并按变体、源码锁和配置隔离，
容量限制为 2 GiB。第三方源码按固定提交浅拉取。

完整构建会生成 `fast-base-<commit>`，包含专用 standalone ImageBuilder。
`Fast RT-ACRH17 image`，输入成功的完整矩阵 run ID 和 `variant`。它按所选变体
下载对应的 ImageBuilder，检查源码、包配置与构建
feeds、软件包清单、主题上游或包 Makefile 时必须重新完整构建。

快速构建只交付 sysupgrade；首次内存启动测试使用对应完整构建的 initramfs。
快速构建不会重新编译内核或重新编译上游主题。固件保留 BBR、irqbalance、UA3F、
SmartDNS；启用 mwan3 或代理重写时应先验证正常路径，再在实机比较软件卸载开关
对吞吐、重写和故障切换的影响，不把加速开关全部打开作为默认优化。

完整矩阵构建成功后，Actions 会自动创建一个以 `build-<run_id>` 命名的 GitHub
Release。Release 只附加三个活动变体的 `sysupgrade.bin`；对应的 initramfs、构建配置和
完整日志仍保留在同一次 Actions 的 artifacts 中。首次测试请先确认 OpBoot 版本是否
支持 RAM/临时启动，并使用同一变体的 initramfs；确认设备可正常启动后再刷对应的
sysupgrade.bin。Release 流程不会生成或写入 ART、EEPROM、Factory、校准或 Bootloader
分区内容。


## 版本命名与兼容性审查

- `codex/openwrt-24.10`：OpenWrt Campus，原 main 分支，UA3F + mwan3 校园版。
- `codex/immortalwrt-24.10`：ImmortalWrt Campus，UA3F + mwan3 校园版。
- `codex/immortalwrt-24.10-singlewan`：ImmortalWrt Single WAN，UA3F 单上联版。
- `codex/openwrt-24.10-singlewan`：历史兼容分支，代码树与 OpenWrt Campus 相同，已退出构建矩阵。

LuCI 网关字段转义和折叠区域校验提示。包配置与成品 manifest 同时检查明确排除的包，
并检查 libustream 提供者冲突。恢复重试通过行为测试验证。

及其 LuCI 页面。USB 上联仍可在网络接口页面配置；多出口的自动策略切换由校园版提供。
所有版本的软件和硬件转发卸载默认关闭，实际吞吐和联合运行仍需实机验证。


## 2026-09-12 审查更新

此前已完成产物 `build-34676435773` 的四种镜像已通过 SHA-256、设备 tar/FIT
结构、SquashFS、包清单、脚本来源及权限核对；详情见 [审查记录](docs/CODE_AUDIT.md)。
后续矩阵构建先通过 Linux 双 WAN 路由和 NFQUEUE 标记测试，再编译固件。
构建启动时固定三个活动变体的提交，Release 附带三个 `.bin` 的 `sha256sums`。

保留配置升级时，初始化脚本保留已有密码、网络、Wi-Fi 和服务选择；全新安装
继续使用上文的默认配置。旧版本通过已配置的 root 密码识别已安装系统。
首次安装后应修改默认管理密码和无线密码。

TurboACC 在 UA3F 或已启用的 mwan3 存在时关闭不兼容的流量卸载。
SmartDNS 的新安装配置将监听限制到回环设备，缓存上限设为 1024 条且不落盘。

快速打包按所选变体检出源码，只有源码、包配置和补丁指纹与完整构建一致时才复用
ImageBuilder。此次补丁和包版本已变化，必须先完成一次新的完整构建。


## 2026-09-15 刷机后检测与修复脚本

此前所有验证都发生在仓库这一侧：离线镜像的结构与哈希、CI 里的 network namespace
透明改写、Kconfig 符号。这些能证明镜像是对的，不能回答「这台刚刷完的机器现在到底
对不对」——而那正是刷完机站在路由器旁边时唯一想知道的事。`scripts/acrh17-doctor.sh`
就是补这一段的。

一个脚本，两种跑法，内容完全相同：

```sh
# ssh 只自动尝试 id_rsa/id_ecdsa/id_ed25519，这台路由器的钥匙不在其中，所以两种
# 远程脚本都要带 --ssh-key
./scripts/acrh17-doctor.sh --host root@192.168.5.1 --ssh-key ~/.ssh/id_acrh17
ssh root@192.168.5.1 'sh -s' < scripts/acrh17-doctor.sh   # 或直接在路由器上跑
```

默认是 `check`，只读，不改任何配置；`fix` 在此基础上把安全项修回去。检查按平台与
展开，覆盖的都是前几节里踩过的坑：`sysupgrade` 重建 `rootfs_data` 后 watchcat/ddns/
mwan3 需要重新禁用、`90-acrh17` 的守卫是否真的跳过了出厂默认、UA3F 或 mwan3 在跑时
TurboACC 的三个卸载必须为 0、UA3F 的 L3 重写三元组、`mwan3.globals.mmx_mask` 与
机是否还自洽。

边界是刻意划的。会断线或者会覆盖用户选择的修复不进默认路径：LAN 地址、WAN 协议、
Wi-Fi 密码、无线监管域、用户主动禁用的无线电台和 2.4G/5G 信道只报告不修改，
无线模式（HT20/VHT80）要 `--fix-wifi`，
在环境变了以后不会自己纠正，只会把人从好信道推到坏信道上（这条是 09-15 踩出来的，
见下面 09-15 的信道一节）。模式是另一类东西——HT20/VHT80 是网卡能力问题，跟邻居
无关，所以照旧强制。
`fix` 的每一项都是幂等的，修完再跑一次 `check` 应当干净无 FAIL。

`tests/test_doctor.py` 用假根目录加假 `PATH` 覆盖它，28 项。其中两条是这套东西能用
的前提：一条逐字节比对 `check` 前后的整棵假根目录，证明只读模式真的什么都没动；一条
在 `fix` 之后再跑一次 `check`，证明修复收敛而不是每次都报同一批问题。远程模式另占
一组：假 `PATH` 上放一个只记账的 `ssh`，用它验证 `--ssh-key` 确实变成了 `-i` 加
`IdentitiesOnly`，以及不带钥匙时这两个参数真的不出现。另外一组同步
测试把脚本里的常量钉死在仓库事实上——服务开关列表对 `90-acrh17`、TurboACC 的键对
`patch-turboacc-runtime.py`、日志字符串对运行时补丁、DNS 条目对 `uci-defaults`、
keep.d 条目对 `files/lib/upgrade/keep.d/acrh17`，上游改了而这里没跟着改就会直接变红。

夹具本身也是被测对象。清理 `/var/run/mwan3` 那段原本用的是 `rmdir`，而真机上这个
目录里必然有 `iface_state/`、`iptables_log/`、`mmx_mask`，`rmdir` 只会报
`Directory not empty` 然后放弃——修复从上线起就是摆设。它能一路绿到 09-15，是因为
夹具当年用 `mkdir` 造了个**空**目录，恰好是 `rmdir` 唯一删得掉的东西。现在夹具按真机
的样子造残留，`rmdir` 一改回去那条用例立刻变红（已做反事实验证）。

## 2026-10-24 第一次矩阵构建失败：配方的两次展开

run #68 四个变体全红，是两个互不相干的错误。

`openwrt-campus` 死在 `Compile firmware`，日志里是这句：

```
tar -xzf .../dl/uu.tar.gz -C .../uuplugin-14.10.6
uuplugin:  missing from uu.tar.gz
```

注意「uuplugin:」后面有两个空格——`$f` 是空的。`Build/Prepare` 里写的是 shell
循环 `for f in uuplugin ... ; do [ -f $(PKG_BUILD_DIR)/$$f ] || ...`，看起来没问题：
`$$` 在 make 里就是 `$`。但 OpenWrt 会把配方展开**两次**——`$(eval $(call
Build/CoreTargets))` 生成规则时展开一次（`$$f` → `$f`），规则体真正执行时再展开
一次（`$f` 被当成 make 变量 `f`，空）。于是 `[ -f .../ ]` 恒假，每个包都判「缺文件」。
改成串联的 `[ -f a ] && [ -f b ] && ...` 就与展开次数无关；配方里不留任何 `$`，
需要的东西全部交给 make 展开。单元测试也补了同一条守卫：配方在第一次展开后若还
残留 `$` 就直接失败，不必等一次完整构建。

另外三个变体死在 `Verify firmware and core packages`，原因是我在 `build.yml` 里
无条件 `cp openwrt/bin/packages/*/base/uuplugin_*.ipk fast-base/packages/`：它们所在
的分支没有这个包，通配符不匹配，`cp` 非零退出。改成先 `ls` 再判断，没有就打印
一行说明并跳过。顺带把通配符放宽成 `*/*`——本地包落在哪个 feed 目录不该由这条
命令假定。
