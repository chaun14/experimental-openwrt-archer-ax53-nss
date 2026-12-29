# 02 · Backup and recovery checks

[Guide index](README.md) · [Previous: Hardware and UART](01-hardware-and-uart.md)

**Goal:** keep a verified copy of the NAND data pages and extract this router's ART calibration before building an image. The backup omits out-of-band (OOB) bytes. Treat every output file as private.

## Check the flash layout

At a fresh U-Boot prompt, run each command separately and keep the output locally.

```text
nand info
nand bad
smeminfo
printenv tp_boot_idx
printenv fsbootargs
printenv bootargs
```

The tested unit reported a 128 MiB NAND, 2 KiB pages and 128 KiB eraseblocks. On this loader, `smeminfo` also attached UBI and printed a scan log before the partition table. All three `printenv` commands returned `not defined`. This is expected on that unit. Record any differences. Do not change the boot selector.

| Partition | Start | Size |
| --- | --- | --- |
| `0:ART` | `0x004c0000` | `0x00100000` |
| `rootfs` | `0x00640000` | `0x02a00000` |
| `rootfs_1` | `0x03040000` | `0x02a00000` |

**Stop if the layout or RAM geometry differs, or if any bad blocks are listed.** The fixed offsets assume that no block is skipped. The tested board's [full layout](../nss/persistence/README.md#storage-layout) includes space beyond the last named partition.

## Connect the PC

Connect the Linux host directly to LAN4 and isolate the router from the rest of the network. Choose two different, unused IPv4 addresses on the same subnet. Assign the host a static address and check it with `ip -br -4 addr`.

Replace each placeholder, including the angle brackets, with the same value throughout the backup and TFTP boot stages.

| Placeholder | Meaning |
| --- | --- |
| `<HOST_IP>` | IPv4 address of the Linux host's wired interface. This is the TFTP endpoint for both uploads and downloads. |
| `<UBOOT_IP>` | Temporary IPv4 address of the AX53 while U-Boot is running. |
| `<NETMASK>` | Subnet mask shared by both devices, in dotted decimal notation. |
| `<LAN_HOST_IP>` | Wired PC address after OpenWrt starts. Check it again before the optional iperf3 test. |

Enter plain addresses without a prefix length. At the U-Boot prompt, run one line at a time. Repeat these temporary settings after a reset. Never save them to flash.

```text
setenv ipaddr <UBOOT_IP>
setenv serverip <HOST_IP>
setenv netmask <NETMASK>
setenv ethact eth1
setenv autostart no
ping ${serverip}
```

U-Boot expands `${serverip}` itself. Wait for the host to be reported as alive. A successful ping establishes IP connectivity. The first transfer will test TFTP separately.

The [OpenWrt LAN address](04-booting-openwrt.md#verify-the-running-system) takes over after Linux boots. Avoid assigning that address to the host.

## Capture and verify

Stop any TFTP server listening on the wired address, then start the [NAND receiver](scripts/README.md#receive-and-verify) on the same host.

Follow the receiver's prompts at the U-Boot console. Each of the eight 16 MiB transfers must match the CRC32 calculated by U-Boot. Stop on any read error or skipped block. Do not paste a batch of commands.

Verify the backup from the repository root before proceeding.

```sh
(
    set -eu
    cd ../ax53-backup
    test "$(wc -l < SHA256SUMS)" -eq 10
    sha256sum -c SHA256SUMS
    test "$(wc -c < AX53-NAND-128MiB.bin)" -eq 134217728
    test "$(wc -c < ART.bin)" -eq 1048576
    cmp -n 1048576 -i 4980736:0 AX53-NAND-128MiB.bin ART.bin
    echo 'Backup verification passed'
)
```

Proceed only after ten successful checksum results and `Backup verification passed`. Store a second verified copy separately. The secondary slot is not a substitute for a backup. Even starting stock firmware can change shared data on flash.

Once the receiver has finished and U-Boot is idle at `IPQ5018#`, you can power down the router during the build. Restore Internet access on the PC for the source downloads. Reconnect the isolated LAN4 link before guide 04.

## References

- [U-Boot TFTP upload command](https://docs.u-boot.org/en/latest/usage/cmd/tftpput.html)
- [Readback findings on the tested unit](../nss/persistence/README.md#what-the-readbacks-established) · [Recovery limits](06-restoring-stock.md)

**Next:** [03 · Building OpenWrt](03-building-openwrt.md) · [Troubleshooting](troubleshooting.md)
