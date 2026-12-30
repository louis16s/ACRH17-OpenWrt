# ASUS RT-ACRH17 OpenWrt

为 ASUS RT-ACRH17（OpenWrt 设备配置 `asus_rt-ac42u`）构建的校园网路由器固件，基于 OpenWrt 24.10 和 ImmortalWrt 24.10。两个版本共用一套功能与配置，源码提交固定在 [`sources.env`](sources.env)。

[查看 GitHub Actions 构建与固件](https://github.com/louis16s/ACRH17-OpenWrt/actions)
 · [下载升级镜像](https://github.com/louis16s/ACRH17-OpenWrt/releases)

## 两个版本怎么选？

**第一次使用，建议选 OpenWrt Campus。已经用上其中一版且运行正常，升级时继续选同一版。** 例如，现在用的是 ImmortalWrt，就下载文件名以 `immortalwrt-campus-` 开头的固件。

在路由器后台打开「状态 → 概览」，查看「固件版本」。两个版本都适用于 RT-ACRH17，文件名里的 `asus_rt-ac42u` 是这台路由器使用的设备配置名。

| 后台显示的系统 | 下载文件名前缀 | 对应源码分支 |
| --- | --- | --- |
| OpenWrt | `openwrt-campus-` | [OpenWrt 24.10](https://github.com/louis16s/ACRH17-OpenWrt/tree/codex/openwrt-24.10) |
| ImmortalWrt | `immortalwrt-campus-` | [ImmortalWrt 24.10](https://github.com/louis16s/ACRH17-OpenWrt/tree/codex/immortalwrt-24.10) |

**日常功能相同。** 两版都带中文 LuCI、Footstrap 主题、UA3F、UU 加速器、IPv6 和多 WAN。默认接一条网线即可使用，多 WAN 默认关闭。

**区别在系统来源。** OpenWrt 版基于 OpenWrt 原项目，ImmortalWrt 版基于它的衍生项目。两边分别使用各自的系统源码、软件包和 LuCI，因此系统补丁、软件版本和个别设置页面可能有差异。没有证据表明其中一版在这台设备上一定更快。安装额外插件时请使用当前系统的软件源，尤其不要混装另一版的内核模块。

## 下载与升级

在 [Releases](https://github.com/louis16s/ACRH17-OpenWrt/releases) 中按上表选择一个 `*squashfs-sysupgrade.bin` 和同一 Release 的 `sha256sums`。如果路由器还在运行华硕原厂系统，请先看下方的原厂安装说明，不要直接上传升级镜像。

1. 在 LuCI「系统 → 备份与升级」下载配置备份。
2. 校验下载文件。Linux 使用 `sha256sum 固件文件名.bin`，macOS 使用 `shasum -a 256 固件文件名.bin`，将输出与 `sha256sums` 中同名文件的值比对。
3. 对已运行兼容 OpenWrt 固件的 RT-ACRH17，在 LuCI 上传镜像并检查兼容性。也可以通过 SSH 对已复制到路由器的镜像运行 `sysupgrade -T /tmp/固件文件名.bin`。兼容性检查失败时停止升级。

原厂固件或 OpBoot 启动的设备需要根据当前引导程序确认安装方式。Actions artifacts 中的 `*initramfs-uImage.itb` 用于支持 FIT/initramfs 的 OpBoot 临时启动测试。保留 ART、EEPROM、Factory、校准数据和 Bootloader 分区。

从旧版 swconfig 跨版本迁移到 DSA 时，先备份并重新配置网络。保留配置升级后，如需继续使用 mwan3、watchcat 或 DDNS，在 LuCI「系统 → 启动项」重新启用对应服务并验证。

## 首次启动

| 设置 | 默认值 |
| --- | --- |
| LuCI 地址 | `https://192.168.5.1` |
| 用户名 / 密码 | `root` / `password` |
| 2.4 GHz Wi-Fi | `ACRH17-2.4G`，自动信道，HT20，WPA2-PSK 密码 `louis16s` |
| 5 GHz Wi-Fi | `ACRH17-5G`，自动信道，VHT80，WPA2-PSK 密码 `password` |
| 无线国家码 | `AU` |
| 时区 | `Asia/Shanghai`（UTC+8） |

以上密码仅用于全新安装或恢复出厂设置。保留配置升级会沿用现有密码和信道。若原先固定了信道，可在「网络 → 无线」分别编辑两个频段，将「信道」改为「自动」并保存应用。首次登录后请修改管理密码和两个频段的公开默认密码。

首次使用当前浏览器登录默认主题的管理后台时，会看到校时提醒。如果网络无法正常连接，请先确认电脑或手机时间正确，再打开「系统 → 系统」，点击「与浏览器同步」。

路由器没有硬件时钟，刚通电时显示的日期可能偏早。WAN 联网后，系统可直接向 `121.199.69.55`、`203.107.6.88`、`8.149.241.96` 请求校时，无需先解析域名。时间校准后，SmartDNS 才能正常验证加密 DNS 服务器的证书。校园网如果要求先认证，请先完成认证。

两个版本都在系统默认设置完成后配置授时，避免 ImmortalWrt 中文初始化脚本覆盖 IP 地址。默认只监听 WAN 的 DHCP 授时事件。升级时仅迁移已知默认列表，保留自定义授时地址、已指定的接口和手动关闭的校时设置。

首次安装使用自签名 HTTPS 证书。SSH 仅限 LAN 密钥登录，请先在 LuCI 系统管理中添加自己的公钥。保留配置升级沿用原有设置。

请按所在地调整无线国家码。

## 网络配置

### 单 WAN

将校园网上联接入 WAN 口，WAN 默认通过 DHCP 获取地址。若学校要求登录，按校方提供的方式完成认证。

### 多 WAN

`mwan3` 默认关闭。接口上下线时，热插拔脚本先检查服务状态，避免在服务关闭时创建运行目录，导致 LuCI 误报。先在 LuCI「网络 → 接口」创建并验证每条真实上联，再在 mwan3 中配置接口、成员、策略和检测地址，最后启用服务。固件不会替不存在的接口创建上联。

首次启动模板为现有 IPv4 mwan3 接口设置探测目标：`223.5.5.5`、`119.29.29.29` 和 `114.114.114.114`。校园网可能屏蔽公共 DNS，请按实际网络替换为可达的校园网关或 DNS。

### IPv6

默认通过 `wan6` 使用 DHCPv6。LAN 的公网 IPv6 地址依赖上游前缀委派。默认 mwan3 策略管理 IPv4，IPv6 多 WAN 需单独配置和验证。

### USB 上联

插入手机或随身 Wi-Fi 并开启 USB 网络共享后，在 LuCI「网络 → 接口」创建接口，选择实际枚举出的设备并使用 DHCP。设备名可能不是 `usb0`。将新接口加入正确的防火墙区域，并配置与主 WAN 不同的 metric。

MBIM 调制解调器应选择 LuCI 的 MBIM 协议并填写运营商提供的 APN/SIM 参数。USB 打印机可在「服务 → p910nd」配置；默认打印服务关闭。

## LuCI 服务

默认使用 Footstrap 主题，提供中文界面和 HTTPS 管理。LuCI 还包含软件包管理、用户命令和 Turbo ACC 页面。软件与硬件流量卸载默认关闭，BBR 拥塞控制默认启用。固件启用 64 MiB zram 和 irqbalance。

- **UA3F** 在全新安装时默认启用，服务模式为 `NFQUEUE`。保留配置升级会沿用原模式。如需切换，在 LuCI「服务 → UA3F → 通用设置」中将「服务模式」改为 `NFQUEUE`，然后保存并应用。使用明文 HTTP 请求验证 User-Agent 改写。
- **UU 加速器** 默认启用。先在 UU 手机 App 中绑定路由器，再到「服务 → UU 加速器」查看进程、云端连接、本地 API 和远程开机指引。展开「插件日志」才读取最近的日志。修改开关或日志级别后点「保存并应用」。
- **SmartDNS** 通过本机回环接口的 `6053` 端口接收 dnsmasq 转发的查询。OpenWrt 版使用腾讯和阿里三个 DoH 上游，ImmortalWrt 版优先使用腾讯，阿里两个地址备用。防火墙接管 LAN 的 TCP/UDP 53，禁止路由器向 WAN 发送明文 DNS。加密上游不可用时解析会失败，校园专用域名可能无法解析。可在「服务 → SmartDNS」修改上游。
- **p910nd**：默认关闭。连接打印机后，在 LuCI 选择实际设备并启用；客户端使用 RAW/AppSocket，默认 TCP 端口为 `9100`。
- **watchcat 和 DDNS**：已包含但默认关闭。完成相应配置后再启用。

### 内存与升级

UU 直接运行固件内的程序，`/tmp/uu` 只存放链接和运行数据，省去约 5.55 MiB 的二进制副本。停止服务或生成升级备份时，插件会将已变更的绑定信息保存到 `/etc/uu/id`。从旧版首次升级前，若刚重新绑定过 UU，请先停止一次插件，再备份和升级。

全新安装时，dnsmasq 缓存 256 条，SmartDNS 缓存 1024 条。保留配置升级会沿用原缓存大小。可在「网络 → DHCP/DNS」调整 dnsmasq 的缓存大小。[审查记录](docs/CODE_AUDIT.md)列出了两版的仿真测量方法和结果。

## 构建与产物

向 `codex/openwrt-24.10` 推送固件或构建改动会启动完整矩阵构建。也可在 Actions 页面手动运行 `RT-ACRH17 Firmware Matrix`。完整编译和快速打包都会验证镜像结构、包清单与版本信息，并从镜像中逐文件核对首次启动脚本、UU 插件和 LuCI 界面。

完整编译启动时会锁定两个分支的提交。两版固件共用本次 GitHub Actions 运行的开始时间，版本号按北京时间显示为 `YYYYMMDD-HHMM`。发布前会解包核对 `OPENWRT_BUILD_DATE`、SquashFS 创建时间和 `/etc/openwrt_release` 的文件时间，三者都须与 `version.txt` 中的 `source_date_epoch` 一致。无硬件时钟的路由器可在首次启动时用这个时间作为起点，联网后仍由 NTP 校准。

成功的矩阵构建会发布两个 `sysupgrade.bin` 和 `sha256sums`。initramfs、构建配置、manifest、源码锁定信息和完整日志保存在同一次运行的 Actions artifacts 中。

可用仓库脚本一次性下载并校验指定运行的两个升级镜像。将运行编号替换为 Actions 页面 URL 中的数字：

```sh
./scripts/check-release.sh 48487715005
```

脚本检查 Release 中两个目标镜像各自的 SHA-256，并在临时目录完成后自动清理。默认通过本机 SOCKS5 代理 `127.0.0.1:10808` 访问 GitHub；其他网络环境可设置 `ACRH17_GITHUB_PROXY` 覆盖代理地址。

### 快速打包

快速包使用本次打包开始时的北京时间（格式 `YYYYMMDD-HHMM`），同一轮的两版共用时间戳。可在 LuCI「状态 → 概览」或 SSH 登录横幅查看，并与产物中的 `version.txt` 对照。提交号取自各分支本次打包的代码，内核版本和上游源码修订号沿用完整构建。

在 Actions 打开 [Fast RT-ACRH17 image](https://github.com/louis16s/ACRH17-OpenWrt/actions/workflows/fast-image.yml)，选择 Run workflow。填写仍保留基线产物的成功完整构建 ID（运行链接末尾的数字），默认选项 `both` 并行打包两个分支，也可只选一个。两个分支都成功并通过校验后，自动发布到 [GitHub Releases](https://github.com/louis16s/ACRH17-OpenWrt/releases)，只附带 OpenWrt 和 ImmortalWrt 各一个升级镜像及一份 `sha256sums`。单分支打包只生成 Actions 产物，任一分支失败时不发布。

- LuCI 页面、主题模板和静态资源按路由器上的安装路径放在 `files/`，例如 `files/usr/share/ucode/luci/template/themes/footstrap/footer.ut`。
- UU 插件可直接修改现有控制器、CBI 模型、两份页面模板和仪表盘 CSS。打包后逐个比对镜像内的界面文件。
- 修改源码版本、编译配置、补丁、软件包依赖或后台程序，增删包内文件或删除旧覆盖文件，需要重新完整编译。快速打包仅生成 sysupgrade 镜像，不生成 RAM 启动镜像。

将两个分支同步推送时，在 OpenWrt 分支最后一条提交信息中加入 `[fast-image]`，即可用最近成功的完整构建并行快速打包两个版本，跳过完整编译。基线不兼容时需手动启动完整构建。普通代码推送仍触发完整编译。

## 刷机后检查

在仓库根目录运行以下命令，通过 SSH 检查路由器配置。

```sh
./scripts/acrh17-doctor.sh --host root@192.168.5.1
./scripts/acrh17-doctor.sh fix --host root@192.168.5.1
```

默认 `check` 只读，报告可用内存、zram 实际占用、UU 临时目录大小、无线模式和 UA3F 状态。`fix` 会修改路由器配置，请先查看检查结果。单独使用 `--fix-wifi` 只修正无线模式，保留信道，不能与 `check` 同用。刷机后按实际使用场景验证 Wi-Fi、WAN、IPv6、USB 和多 WAN 切换。

## 维护资料

- [代码与固件审查记录](docs/CODE_AUDIT.md)
- [已审查构建产物记录](docs/artifact-audit-34676435773.json)
- [上游源码版本锁](sources.env)
