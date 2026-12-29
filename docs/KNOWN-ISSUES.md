# AX53-NSS known issues

## Memory under load

An early NSS build ran out of memory during a long download. With the core 0 high watermark set to `4608`, the [90-second tests](../README.md#sustained-traffic-and-memory) completed with about 11 MiB of available memory at the lowest sample. Check [memory and allocation counters](../guides/troubleshooting.md#wireless-and-memory) if clients disconnect under load.

## Ethernet flow control

During a Wi-Fi upload with WAN bridged into LAN, the switch sent PAUSE frames on the internal link to the SoC. The external WAN port sent none during that test. If throughput fluctuates, compare `ethtool -S eth0` and `ethtool -S wan` before and after the same transfer. Record the traffic direction and which port connects to the upstream router.

## Recovery

A failed write to the primary slot can require UART and TFTP recovery. The [secondary slot test](../guides/06-restoring-stock.md#what-the-secondary-slot-proves) reached early userspace. Do not rely on automatic rollback. Keep a [verified backup](../guides/02-backup-and-recovery.md) before installation or upgrade.

See [troubleshooting](../guides/troubleshooting.md) for installer refusals, SSH access and DFS delays.
