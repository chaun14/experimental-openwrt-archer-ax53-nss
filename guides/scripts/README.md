# AX53 v1 NAND backup receiver

[receive-nand.py](receive-nand.py) runs on the wired PC with Python 3.9 or later and the standard library. The operator enters the displayed commands at the U-Boot console. The script accepts TFTP uploads only. It never sends commands to the router.

## Before starting

- This layout is specific to the tested Archer AX53 (EU) v1. Confirm a 128 MiB NAND, 128 KiB eraseblocks, 2 KiB pages and a 1 MiB ART partition at `0x004c0000` using `nand info`, `smeminfo` and the boot log.
- Check `nand bad`. **Stop if any bad blocks are listed.** U-Boot can skip bad blocks during a read, which would invalidate the fixed offsets used here.
- Use an isolated wired connection. TFTP has no authentication or encryption. The source IP filter alone cannot protect a backup. Check the [Linux firewall rules](../02-backup-and-recovery.md#linux-firewall) on that link. The PC must be able to bind port 69.
- Use a new directory outside the repository, under an existing private parent with at least 400 MiB free. Backups can contain credentials and device-specific keys.

## Receive and verify

Use the [addresses chosen for the isolated link](../02-backup-and-recovery.md#connect-the-pc). Replace `<HOST_IP>` with the wired PC address and `<UBOOT_IP>` with the temporary U-Boot address of the router. Run from the repository root.

```sh
sudo setpriv --reuid="$(id -u)" --regid="$(id -g)" --init-groups \
    --inh-caps=+net_bind_service --ambient-caps=+net_bind_service --no-new-privs \
    /usr/bin/python3 -I guides/scripts/receive-nand.py \
    --host "<HOST_IP>" --router "<UBOOT_IP>" --output ../ax53-backup
```

This uses [setpriv](https://man7.org/linux/man-pages/man1/setpriv.1.html) from util-linux to run Python as your user with permission to [bind privileged ports](https://man7.org/linux/man-pages/man7/capabilities.7.html). The backup stays readable by your build account. If your user can already bind UDP port 69, start the command at `/usr/bin/python3` and omit the first two lines.

For each of the eight 16 MiB chunks, the receiver prints a `nand read`, `crc32` and `tftpput` command. Run them **one line at a time**. Each read reuses RAM at `0x44000000`. Stop on any read error, skipped block or byte count other than 16,777,216. Enter the eight hexadecimal digits reported by U-Boot at the PC prompt after each transfer.

The receiver accepts only the expected filename from the configured IP. It stops on a CRC mismatch or timeout. If interrupted, keep the incomplete directory separate and start again in a new directory.

| Output | Contents |
| --- | --- |
| `nand0.bin` through `nand7.bin` | Verified chunks in ascending NAND address order |
| `AX53-NAND-128MiB.bin` | Concatenated data pages without OOB bytes |
| `ART.bin` | Private calibration backup for the [local RAM build](../03-building-openwrt.md#build-the-initramfs-profile). NAND builds read ART on the device. |
| `SHA256SUMS` | Checksums for all ten files |

Verify the manifest from inside the backup directory with `sha256sum -c SHA256SUMS`. CRC32 checks the transfer against RAM. The manifest lets you check the files later. Neither establishes that the backup can be restored. Keep a second private copy.

## Validation

**Hardware test.** On one AX53 EU v1 running the original U-Boot 2016.01, the current receiver captured all eight 16 MiB chunks after OpenWrt installation. All eight CRC32 values matched U-Boot. An independent check verified the ten SHA-256 entries, chunk order and 128 MiB image size. The extracted ART matched the original backup byte for byte, and both Wi-Fi calibration checksums passed.

Only the primary firmware partition differed from the [snapshot taken after the secondary TP-Link boot](../../nss/persistence/README.md#what-the-readbacks-established). The other 16 ranges matched. This test verified readback only. Full restoration remains untested.

**Local tests.** A simulated client on an isolated Linux network uploaded eight 16 MiB chunks using 512-byte and 1468-byte TFTP blocks. We verified the assembled data, ART extraction, checksums and file ownership. We also reconstructed the original NAND and ART files from the eight saved chunks.
