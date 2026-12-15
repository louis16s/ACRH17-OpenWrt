# ASUS RT-ACRH17 OpenWrt

为 ASUS RT-ACRH17（OpenWrt 设备配置 `asus_rt-ac42u`）构建的校园网路由器固件，基于 OpenWrt 24.10 和 ImmortalWrt 24.10。两个版本共用一套功能与配置，源码提交固定在 [`sources.env`](sources.env)。

[查看 GitHub Actions 构建与固件](https://github.com/louis16s/ACRH17-OpenWrt/actions)
 · [下载已发布的升级镜像](https://github.com/louis16s/ACRH17-OpenWrt/releases)

## 固件版本

| 发行版 | 分支 | 用途 |
| --- | --- | --- |
| OpenWrt Campus | `codex/openwrt-24.10` | OpenWrt 24.10 基础固件 |
| ImmortalWrt Campus | `codex/immortalwrt-24.10` | ImmortalWrt 24.10 基础固件 |

每次完整构建会并行生成这两个版本。两个版本都包含多 WAN 软件包；只连接一条上联时可按普通单 WAN 使用。

## 功能

- LuCI 使用 Footstrap 主题，提供中文界面和 HTTPS 管理。
- UA3F 默认启用并随系统启动，可在 LuCI「服务 → UA3F」管理。
- 内置 IPv6。WAN 通过 DHCPv6 获取上游前缀，路由器从中为 LAN 分配子网。
- 内置 `mwan3` 和 LuCI 管理页，首次启动默认关闭多 WAN 服务。
- 内置网易 UU 插件和 LuCI 页面，显示插件状态，并提供 UU 远程开机指引。
- 支持 USB 网络共享、MBIM 调制解调器和 USB 打印机。
- 内置 SmartDNS、BBR、zram、irqbalance 和刷机后检测工具。
- 软件、硬件流量卸载默认关闭，避免与 UA3F、多 WAN 功能产生冲突。

固件不包含锐捷校园网登录插件。校园网认证需按学校网络要求完成。

## 首次启动

| 设置 | 默认值 |
| --- | --- |
| LuCI 地址 | `https://192.168.5.1` |
| 用户名 / 密码 | `root` / `password` |
| 2.4 GHz Wi-Fi | `ACRH17-2.4G`，WPA2-PSK 密码 `password` |
| 5 GHz Wi-Fi | `ACRH17-5G`，WPA2-PSK 密码 `password` |
| 无线国家码 | `AU` |
| 时区 | `Asia/Shanghai`（UTC+8） |

首次安装使用自签名 HTTPS 证书。SSH 仅限 LAN 密钥登录，请先在 LuCI 系统管理中添加自己的公钥。保留配置升级沿用原有设置。

默认密码仅用于首次配置。联网前请修改路由器管理密码和 Wi-Fi 密码，并按所在地调整无线国家码。

## 选择镜像与刷机

构建产物中有两种主要镜像：

| 文件 | 用途 |
| --- | --- |
| `*initramfs-uImage.itb` | 仅在当前 OpBoot 明确支持 FIT/initramfs RAM 启动时临时测试，不会永久安装固件 |
| `*squashfs-sysupgrade.bin` | 路由器已运行兼容的 OpenWrt 固件时，通过 LuCI 或 `sysupgrade` 升级 |

尚未确认设备上 OpBoot 的版本和镜像上传方式。开始刷写前先确认 OpBoot 文档支持的启动方式，并备份现有配置。若设备拒绝镜像或兼容性检查失败，应停止操作；不要绕过检查，也不要写入 ART、EEPROM、Factory、校准数据或 Bootloader 分区。

OpenWrt 24.10 使用 DSA。旧版 swconfig 网络配置不能直接迁移，跨版本升级建议备份后重新配置网络。

保留配置升级后，固件会关闭 mwan3、watchcat 和 DDNS 的开机自启。若之前使用了这些服务，请在 LuCI「系统 → 启动项」重新启用所需项，再确认多 WAN 切换或定时任务正常。

## 网络配置

### 单 WAN

连接一条上联到 WAN 口即可按普通单 WAN 使用，不需要配置 mwan3。WAN 使用 DHCP；LAN 地址为 `192.168.5.1`。

### 多 WAN

`mwan3` 默认未启用。先在 LuCI「网络 → 接口」创建并验证每条真实上联，再在 mwan3 中配置接口、成员、策略和检测地址，最后启用服务。固件不会替不存在的接口创建上联。

首次启动模板为现有 IPv4 mwan3 接口设置探测目标：`223.5.5.5`、`119.29.29.29` 和 `114.114.114.114`。校园网可能屏蔽公共 DNS，请按实际网络替换为可达的校园网关或 DNS。

### IPv6

默认通过 `wan6` 使用 DHCPv6。LAN 的公网 IPv6 地址依赖上游前缀委派。默认 mwan3 策略管理 IPv4，IPv6 多 WAN 需单独配置和验证。

### USB 上联

插入手机或随身 Wi-Fi 并开启 USB 网络共享后，在 LuCI「网络 → 接口」创建接口，选择实际枚举出的设备并使用 DHCP。设备名可能不是 `usb0`。将新接口加入正确的防火墙区域，并配置与主 WAN 不同的 metric。

MBIM 调制解调器应选择 LuCI 的 MBIM 协议并填写运营商提供的 APN/SIM 参数。USB 打印机可在「服务 → p910nd」配置；默认打印服务关闭。

## LuCI 服务

- **UA3F**：默认启用，提供 User-Agent 改写。它不解密 HTTPS；验证改写时使用 HTTP 请求。出现网站或认证兼容问题时，可先在 LuCI 中关闭 UA3F 对比。
- **UU 加速器**：插件默认启用；第一次使用先在 UU 手机 App 中添加并绑定路由器，再查看「服务 → UU 加速器」中的状态和远程开机指引。该页面提供指引与运行状态，不替代 UU App 的绑定操作。
- **SmartDNS**：本机监听 `6053`，dnsmasq 将查询转发给 SmartDNS，使用腾讯 DoH 和阿里 DoH 备用。防火墙接管 LAN 的 TCP/UDP 53，禁止路由器向 WAN 发送明文 DNS。加密上游不可用时解析会失败，校园专用域名可能无法解析。上游地址可在「服务 → SmartDNS」修改。
- **p910nd**：默认关闭。连接打印机后，在 LuCI 选择实际设备并启用；客户端使用 RAW/AppSocket，默认 TCP 端口为 `9100`。
- **watchcat 和 DDNS**：已包含但默认关闭。完成相应配置后再启用。

## 构建与下载

推送 `codex/openwrt-24.10` 会启动完整矩阵构建；也可在 Actions 页面手动运行 `RT-ACRH17 Firmware Matrix`。构建流程会检查配置、编译两个变体、验证镜像和包清单，并上传产物与日志。

成功的矩阵构建会发布两个 `sysupgrade.bin` 和 `sha256sums`。initramfs、构建配置、manifest、源码锁定信息和完整日志保存在同一次运行的 Actions artifacts 中。构建启动时固定两个变体的提交，固件版本号包含本次构建时间戳。

`Fast RT-ACRH17 image` 可基于成功的完整构建和指定变体重新生成 sysupgrade 镜像；它不重新编译内核，也不适用于首次 RAM 启动测试。

## 刷机后检测

仓库提供只读检查和安全项修复：

```sh
./scripts/acrh17-doctor.sh --host root@192.168.5.1
./scripts/acrh17-doctor.sh fix --host root@192.168.5.1
```

默认 `check` 只报告状态；`fix` 会修复脚本覆盖范围内的安全默认项。检查结果不能代替实机的无线、WAN、IPv6、USB 和多 WAN 联合测试。

镜像大小受设备的 `IMAGE_SIZE` 限制。项目不会生成或修改设备分区布局，也不操作 ART、EEPROM、Factory、校准数据和 Bootloader。

## 维护资料

- [代码与固件审查记录](docs/CODE_AUDIT.md)
- [已审查构建产物记录](docs/artifact-audit-34676435773.json)
- [上游源码版本锁](sources.env)
