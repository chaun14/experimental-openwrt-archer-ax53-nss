# 01 · Hardware and UART

[Guide index](README.md) · **Goal:** receive the boot log and enter commands at the `IPQ5018#` prompt.

## Identify the board

Check the underside label for **Archer AX53 (EU) v1**. Disconnect the power supply and all cables before opening the case. Photograph the board before moving any parts. Compare the header and nearby components to [Samuzora's AX53 article](https://samuzora.com/posts/ax53/archer-ax53), the reference used for this unit. Stop if your PCB differs.

## Locate JP1

On the tested board, look at the component side with the metal shield above the four holes and the **JP1** marking below them. The signal names are from the router's perspective.

```text
              Metal shield
       R77 area       R70 area
       -----------------------
         o     o     o     o
        VCC   GND   RX    TX
                 JP1
```

The test board had open links in the UART signal paths near R77 and R70. The diagram shows orientation only. Several pads sit close together. With power disconnected, identify ground by continuity to the shield and trace each signal back to its own header pin. Verify both ends of each missing link against the board reference before bridging it. Do not join RX to TX or bridge adjacent pads based on proximity. After soldering, inspect for shorts to ground and neighboring pads.

## Connect a serial bridge

Use a USB-to-TTL adapter or an ESP32 running a transparent serial bridge. Check the router's logic level and the adapter's input and output specifications before connecting them. Use a level translator if needed. The voltage measured after a divider does not establish the router's input rating. Leave VCC disconnected and power the router from its own supply.

| JP1 | Bridge | Purpose |
| --- | --- | --- |
| GND | GND | Common reference |
| TX | RX | Read the boot log |
| RX | TX | Send keystrokes to U-Boot |
| VCC | Leave open | No power connection |

**Our test setup.** We used an ESP32-C3 as a USB-to-UART bridge. A resistor divider stepped down the signal from the ESP32 TX pin to the router RX pin. In the other direction, a transistor level shifter raised the router TX signal to the ESP32 RX logic level.

Start with GND and router TX only. Set the serial terminal to **115200 baud, 8 data bits, no parity, 1 stop bit, no flow control**. On Linux, identify the USB bridge and replace `<SERIAL_DEVICE>` with its full device path.

```sh
ls -l /dev/serial/by-id/
picocom -b 115200 --flow n --databits 8 --parity n --stopbits 1 "<SERIAL_DEVICE>"
```

Power up and check that the U-Boot text is legible. Power down before adding the router RX connection. With an ESP32 bridge, keep USB logging separate from the UART sent to the router.

## Verify both directions

Power up again and press Space when `Hit any key to stop autoboot` appears. The countdown is short. Once Ethernet initialization finishes, type these commands individually at `IPQ5018#`.

```text
version
bdinfo
help tftpput
help tftpboot
help bootm
is_sec_boot_enabled
```

The test unit reported U-Boot 2016.01, machine ID `0x08040000`, RAM starting at `0x40000000` and size `0x10000000`. Confirm that `tftpput`, `tftpboot` and `bootm` are all available. The tested loader returned `secure boot fuse is not enabled`. If you cannot confirm that result, stop before attempting to boot the unsigned test image. Disable any automatic Space injection before testing unattended boots.

## Leave the console ready

Keep the router at `IPQ5018#` for the backup. If it starts Linux, restart and interrupt the countdown again. A repeating Space sender can also stop the next normal boot. For passive monitoring, disconnect the bridge TX lead and leave its RX and ground connected. If you see stray input, stop before entering any more commands.

## References

- [picocom serial terminal options](https://manpages.debian.org/trixie/picocom/picocom.1.en.html)
- [Samuzora's AX53 article](https://samuzora.com/posts/ax53/archer-ax53) · [Wayback Machine capture calendar](https://web.archive.org/web/*/https://samuzora.com/posts/ax53/archer-ax53) (availability unconfirmed)
- [OpenWrt hardware page for the AX53 EU v1](https://openwrt.org/inbox/toh/tp-link/archer_ax53_eu_1.0)
- [UART pin routing after Linux starts](../nss/persistence/README.md#uart-receive-routing-after-boot)

**Next:** [02 · Backup and recovery checks](02-backup-and-recovery.md) · [Troubleshooting](troubleshooting.md)
