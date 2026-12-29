# Experimental OpenWrt for TP-Link Archer AX53 (EU) v1

This fork brings Qualcomm **Network SubSystem (NSS)** support to the Archer AX53 (EU) v1. It combines [Jick238's AX53 board support](https://github.com/Jick238/experimental-openwrt-archer-ax53) with [kuncy7's IPQ50xx NSS integration](https://github.com/kuncy7/openwrt-nss-edma). The goal is to evaluate Ethernet and Wi-Fi offload on the IPQ5018 with the RTL8367S switch and 256 MiB of RAM.

[Start here](guides/README.md) · [Try OpenWrt in RAM](guides/01-hardware-and-uart.md) · [Update an installed system](guides/07-sysupgrade.md) · [Recovery](guides/06-restoring-stock.md)

**Running TP-Link firmware?** The experimental [first-install kit](nss/installer/README.md) requires UART, a verified NAND backup and a matching pair of images from [one workflow run](nss/sysupgrade/README.md#github-actions). The conversion has been tested on one EU v1. Neither image belongs in the TP-Link web updater.

[Join the Discord server](https://discord.gg/dzy9uEprCu) to discuss the AX53 NSS port and share test results.

## Which sources to use

| Development target | Source revision | Files in this repository |
| --- | --- | --- |
| AX53 with NSS | [kuncy7/openwrt-nss-edma at `519cb93`](https://github.com/kuncy7/openwrt-nss-edma/tree/519cb93863b997c3e08ddaaa249fa5013d111fb6) | [NSS patches](nss/patches/), [build configuration](nss/ax53.config) and [source notes](nss/README.md) |
| Original AX53 port | [OpenWrt at `3ab5204`](https://github.com/openwrt/openwrt/tree/3ab520425b127d66617bfeb1e2805b4f20109f95) | [Original patches](patches/), [build script](scripts/apply-to-openwrt.sh) and [documentation](docs/) |

Apply only the patches listed for your source tree. For a NAND build, follow the [separate UBI build instructions](guides/05-nand-installation.md#build-a-primary-slot-image). The [hardware report](nss/persistence/README.md#factory-mac-and-uart-test-in-ram) describes what we verified in RAM.

## What this fork adds

- **Board support for the NSS tree.** The AX53 profile connects the RTL8367S switch to GMAC1 over 2500BASE-X and keeps the Linux DSA driver. It configures four LAN ports and a separate WAN.
- **Wi-Fi and calibration.** The build configuration enables ath11k NSS support for the two radios. The [NAND profile](nss/sysupgrade/README.md#runtime-calibration) reads both radios from the local ART partition at boot. The installer reads ART at boot too. The separate, non-writing RAM test profile requires a private ART backup.
- **Memory tuning.** An optional AX53-specific patch lowers the NSS-to-host high watermark on core 0 from 16336 to 4608. Its impact on available memory and burst throughput still needs a controlled comparison.
- **[NAND persistence](nss/persistence/README.md).** The test unit boots from the primary slot with a writable UBIFS overlay. Readbacks matched the original TP-Link bootloader and secondary slot.
- **[Sysupgrade](nss/sysupgrade/README.md).** Two LuCI upgrades and an SSH transition on one unit retained all 34 backup files, including 14 UCI files. The [manual workflow](nss/sysupgrade/README.md#github-actions) builds the versioned upgrade and a matching first-install kit without device data. The private RAM profile keeps upgrades disabled.

## NSS test status

On one Archer AX53 EU v1, the NSS development build reached **698 Mbit/s downstream with one TCP stream**, up from **451 Mbit/s** on the tuned build without NSS (**+55%**). Single-stream upload stayed close at 450 versus 457 Mbit/s. The largest change was in CPU load during downloads.

### Local Wi-Fi throughput

We ran iperf3 between a 5 GHz Wi-Fi 6 client (80 MHz) and a wired Gigabit LAN host on 28 December 2026. Each result below covers one 10-second TCP run. The wired host reported sender throughput for downloads to the client and receiver throughput for uploads. CPU figures are mean utilization per router core during the download.

| Development build | TCP streams | Download (Mbit/s) | Upload (Mbit/s) | Download CPU0 / CPU1 |
| --- | ---: | ---: | ---: | ---: |
| Without NSS, initial settings | 1 | 335 | 345 | 91.8% / 6.7% |
| Without NSS, IRQ redistribution and performance governor | 1 | 451 | 457 | 96.8% / 51.0% |
| NSS enabled | 1 | 698 | 450 | 4.5% / 5.5% |
| Without NSS, tuned | 4 | 420 | &mdash; | 92.1% / 57.9% |
| NSS enabled | 4 | 735 | 619 | 3.1% / 6.8% |

With four streams, download throughput rose **75%** from 420 to 735 Mbit/s. We have no matching four-stream upload result for the tuned build. During the NSS runs, ECM reported active accelerated TCP connections and NSS IPv4 receive counters increased. These counters include background traffic.

The measurements compare development builds on a local bridge. Kernel versions, switch flow control and radio conditions also differed. Isolating the effect of NSS requires repeated runs on the same build with offload toggled. Routed WAN and NAT performance remain unverified.

### Sustained traffic and memory

A longer download on the early NSS build triggered three out-of-memory kills. This prompted the [AX53 buffer adjustment](nss/patches/0002-limit-ax53-v1-nss-buffers.patch). On a later build with the high watermark set to 4608, separate four-stream runs completed **90 seconds each** at **760 Mbit/s down** and **546 Mbit/s up**. Minimum sampled available memory was 11.4 MiB and 11.6 MiB respectively. We recorded no OOM kills or allocation stalls in those two runs. Long-term stability remains open.

These results come from earlier development builds. We also verified LuCI access over LAN4 and brought up both radios. An earlier local initramfs build passed kernel and device tree integrity checks. We restored the original primary slot, confirmed TP-Link boot with the previous configuration and installed the CI sysupgrade package from a locally built RAM installer. All 14 UCI files survived reboot and all 16 MTD ranges outside the primary slot matched the backup taken after the TP-Link boot. The separate private RAM test build still needs a hardware test.

## Credits

- **[Jick238](https://github.com/Jick238/experimental-openwrt-archer-ax53)** developed the original AX53 port and documented the switch wiring, radio calibration, boot behavior and stability investigations. The original source series and hardware reports are preserved below.
- **[kuncy7](https://github.com/kuncy7/openwrt-nss-edma)** integrated NSS with the upstream IPQ5018 Ethernet stack and maintains the [NSS package feed](https://github.com/kuncy7/nss-packages). The [IPQ50xx notes](https://github.com/kuncy7/openwrt-nss-edma/blob/519cb93863b997c3e08ddaaa249fa5013d111fb6/README.ipq50xx.md#acknowledgements) credit Julius Bairaktaris for the upstream-driver approach, ADCDS for early IPQ5018 NSS work, George Moussalem for the IPQ50xx target and Ethernet drivers, and qosmio for packaging and firmware archives.
- **[chaun14](https://github.com/chaun14/experimental-openwrt-archer-ax53-nss)** adapted the AX53 profile to the NSS tree, integrated the calibration helper and board-specific memory settings, and tested the port on an EU v1 unit.
- **[OpenWrt](https://github.com/openwrt/openwrt), [LuCI](https://github.com/openwrt/luci) and Linux contributors** provide the build system, management interface and drivers.

---

## Original AX53 port by Jick238

Experimental port tested on one physical AX53 EU v1. Updated **2026-11-19**; latest documented device observations are from **2026-11-15**. Not official OpenWrt support or a ready-to-flash release. AX53 v2 is outside this project.

## Status

| Component | Observed result |
| --- | --- |
| Linux | aarch64 Linux 6.18.52; integrated stability build cold-booted from NAND |
| NAND | SquashFS root and persistent UBIFS overlay; updated kernel/rootfs readbacks matched build artifacts |
| Ethernet | RTL8367S, MDIO1 address 0x1d, CPU 2500base-x; bridged AP management and traffic verified |
| LAN jack mapping | Complete independent mapping against enclosure labels remains unvalidated |
| SSH / LuCI | Working after configuration recovery |
| 2.4 GHz | IPQ5018 ath11k AP enabled in HE20; traffic observed |
| 5 GHz | QCN6102-family radio; HE160 AP and HE client rates observed |
| Wi-Fi 6 | HE operation observed; not a general regional compatibility or stability guarantee |
| Warm reboot | New integrated kernel has not undergone a controlled warm-reboot acceptance test |
| Routing / NAT | Not validated; tested as a bridged access point |
| Memory | 256 MiB physical, Linux MemTotal 178.93 MiB; experimental RX/TX/monitor limits retained |
| Monitoring | Passive memory, queue/error and packet-loss telemetry; bounded remote receiver |
| Installation | Device-specific NAND maintenance succeeded with failsafe configuration recovery; generic sysupgrade remains deliberately blocked |

A follow-up reached approximately 25.5 hours uptime with no sampled OOM or allocation stalls. Ethernet FCS/symbol and hardware egress-discard counters were zero. Nonzero PAUSE, ingress-discard, software-drop and Wi-Fi RX error counters remain under investigation. These observations do not establish long-term reliability or prove the reduced buffers are free of side effects.

## Source basis and changes

Pinned OpenWrt commit: [`3ab520425b127d66617bfeb1e2805b4f20109f95`](https://github.com/openwrt/openwrt/tree/3ab520425b127d66617bfeb1e2805b4f20109f95), target `qualcommax/ipq50xx`.

- `0001`: AX53 DTS, image profile, bridged AP defaults and sysupgrade refusal guard.
- `0002`: early IPQ5018 GMAC/UNIPHY setup; RTL8365mb neutral-VLAN IVL/PVID handling; Q6 remoteproc bounds, failed-start/dead-root cleanup and resource lifetimes; SMP2P cached-state reset/serialization and AX53 SSR acknowledgement; ath11k wake-CE balancing; experimental memory limits and regulatory-event diagnostics; mac80211 key-upload deferral with limited driver applicability.

The previous standalone 797 SerDes-deferral patch and AX53-specific VLAN translation are superseded alternatives. Do not stack them with this series. Upstream authorship and patch descriptions are retained in the nested patches. See [build notes](docs/BUILD.md), [validation](docs/VALIDATION.md) and [worklog](docs/WORKLOG.md).

## Hardware and calibration

IPQ5018 provides 2.4 GHz. The external radio is documented as QCN6102; the OpenWrt QCN6122-compatible binding and firmware family are shared with QCN6102 boards. The binding name alone does not identify the silicon.

The AX53 uses Q6 root, internal PD1 and external PD2 (`wifi@b00a040`); `wifi@b00b040` stays disabled. Memory mode is 2. WCSS reserves 48 MiB; other firmware/kernel reservations further reduce Linux-visible memory. Driver buffer reductions affect allocations, not MemTotal.

Native calibration must come from the same physical device: IPQ5018 at ART + 0x1000 and external radio at ART + 0x26800, each 0x20000 bytes. Automatic ART extraction is not included. Firmware/calibration dependencies must be supplied explicitly; the profile alone is not a complete working image recipe. See [hardware notes](docs/HARDWARE.md).

## Installation boundaries

No generic flashing command or binary release is provided. A specific updated device required verified backups, resizing/recreating UBI volumes and failsafe configuration restoration. The new rootfs exceeded the old volume capacity. This is not validation of factory-web installation or general sysupgrade safety.

Keep ART, bootloader, boot environment and recovery options intact. A retained stock slot does not guarantee automatic fallback after a kernel starts and hangs. Button-triggered TFTP recovery can write flash and is not equivalent to initramfs boot. See [known issues](docs/KNOWN-ISSUES.md).

Raw backups, calibration, personal configurations, credentials, keys, packet captures and client identities are excluded. This repository concerns AX53/OpenWrt development, not household configuration.

## References

- https://openwrt.org/inbox/toh/tp-link/archer_ax53_eu_1.0
- https://github.com/defencore/openwrt_tp-link_archer_ax53_eu_1.0
- https://github.com/kuncy7/openwrt-ax55-v1
- https://samuzora.com/posts/ax53/archer-ax53
- https://forum.openwrt.org/t/add-support-for-tp-link-ax53/190809

OpenWrt/Linux work retains its licenses and authorship; see COPYING and patch SPDX identifiers.
