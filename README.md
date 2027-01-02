# Experimental OpenWrt for TP-Link Archer AX53 (EU) v1

This fork brings Qualcomm **Network SubSystem (NSS)** support to the Archer AX53 (EU) v1. It combines [Jick238's AX53 board support](https://github.com/Jick238/experimental-openwrt-archer-ax53) with [kuncy7's IPQ50xx NSS integration](https://github.com/kuncy7/openwrt-nss-edma). It targets the IPQ5018 with the RTL8367S switch and 256 MiB of RAM. The AX53 v2 uses a different board profile.

[Start here](guides/README.md) · [Releases](https://github.com/chaun14/experimental-openwrt-archer-ax53-nss/releases) · [Try OpenWrt in RAM](guides/01-hardware-and-uart.md) · [Update an installed system](guides/07-sysupgrade.md) · [Recovery](guides/06-restoring-stock.md)

**Running TP-Link firmware?** The experimental [first-install kit](nss/installer/README.md) requires [compatible UART hardware and precision soldering](guides/01-hardware-and-uart.md), a verified NAND backup and the complete [stock-install ZIP](nss/sysupgrade/README.md#downloads). The conversion has been tested on one EU v1. Neither image belongs in the TP-Link web updater.

[Join the Discord server](https://discord.gg/dzy9uEprCu) to discuss the AX53 NSS port and share test results.

[Hardware](docs/HARDWARE.md) · [Test results](docs/VALIDATION.md) · [Known issues](docs/KNOWN-ISSUES.md) · [Build sources and patches](nss/README.md#source-revisions)

## What this fork adds

- **Board support for the NSS tree.** The AX53 profile connects the RTL8367S switch to GMAC1 over 2500BASE-X and keeps the Linux DSA driver. It configures four LAN ports and a separate WAN.
- **Wi-Fi and calibration.** The build configuration enables ath11k NSS support for the two radios. The [NAND profile](nss/sysupgrade/README.md#runtime-calibration) reads both radios from the local ART partition at boot. The installer reads ART at boot too. The separate, non-writing RAM test profile requires a private ART backup.
- **Memory tuning.** An optional AX53-specific patch lowers the NSS-to-host high watermark on core 0 from 16336 to 4608.
- **[NAND persistence](nss/persistence/README.md#installation-checks).** We installed OpenWrt from restored TP-Link firmware and verified that settings survived reboot. The CI installer also booted in RAM and rejected an existing OpenWrt installation.
- **[Sysupgrade](nss/sysupgrade/README.md).** Two LuCI upgrades and one SSH upgrade preserved all 34 backup files on the test unit. The [workflow](nss/sysupgrade/README.md#github-actions) builds both the update and the first-install kit without device data.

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

These bridged Wi-Fi tests used different kernel versions, switch flow control settings and radio conditions. The results reflect the complete builds.

### Sustained traffic and memory

A longer download on the early NSS build triggered three out-of-memory kills. This prompted the [AX53 buffer adjustment](nss/patches/0002-limit-ax53-v1-nss-buffers.patch). On a later build with the high watermark set to 4608, separate four-stream runs completed **90 seconds each** at **760 Mbit/s down** and **546 Mbit/s up**. Minimum sampled available memory was 11.4 MiB and 11.6 MiB respectively. We recorded no OOM kills or allocation stalls in those two runs.

## AI-assisted development

We used AI tools to help write and debug code and prepare documentation for this fork. We tested the firmware on one Archer AX53 (EU) v1. Errors may remain. Review the [test results](docs/VALIDATION.md) and [known issues](docs/KNOWN-ISSUES.md) before flashing.

## Credits

- **[Jick238](https://github.com/Jick238/experimental-openwrt-archer-ax53)** developed the original AX53 port and documented the switch wiring, radio calibration, boot behavior and stability investigations. See the [original patches and reports at `7596eac`](https://github.com/Jick238/experimental-openwrt-archer-ax53/tree/7596eacce7f39443e21074bcb11194bafe743087).
- **[kuncy7](https://github.com/kuncy7/openwrt-nss-edma)** integrated NSS with the upstream IPQ5018 Ethernet stack and maintains the [NSS package feed](https://github.com/kuncy7/nss-packages). The [IPQ50xx notes](https://github.com/kuncy7/openwrt-nss-edma/blob/5c3d450023b891fd8e07a4dfbca03d9c1e27f865/README.ipq50xx.md#acknowledgements) credit Julius Bairaktaris for the upstream-driver approach, ADCDS for early IPQ5018 NSS work, George Moussalem for the IPQ50xx target and Ethernet drivers, and qosmio for packaging and firmware archives.
- **[chaun14](https://github.com/chaun14/experimental-openwrt-archer-ax53-nss)** adapted the AX53 profile to the NSS tree, integrated the calibration helper and board-specific memory settings, and tested the port on an EU v1 unit.
- **[OpenWrt](https://github.com/openwrt/openwrt), [LuCI](https://github.com/openwrt/luci) and Linux contributors** provide the build system, management interface and drivers.

See [COPYING](COPYING) and the SPDX identifiers in the source files for licensing.
