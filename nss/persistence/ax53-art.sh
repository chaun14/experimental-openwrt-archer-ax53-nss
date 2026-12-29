#!/bin/sh
# Generate the two board files before ath11k probes. Only the working copies
# of cal-ahb-*.bin receive MAC changes from the separate hotplug handler.
ax53_board_valid() {
	[ "$(wc -c < "$1")" = 131072 ] &&
	[ "$(hexdump -v -n 4 -e '1/1 "%02x"' "$1")" = 01000404 ] &&
	hexdump -v -e '1/2 "%u\n"' "$1" |
		awk '{ v = xor(v, $1) } END { exit !(NR == 65536 && v == 65535) }'
}

ax53_read_art() (
	local idx dir
	umask 077
	idx=$(find_mtd_index audit-ART)
	[ "$idx" = 9 ] &&
	[ "$(cat /sys/class/mtd/mtd9/name)" = audit-ART ] &&
	[ "$(cat /sys/class/mtd/mtd9/offset)" = 4980736 ] &&
	[ "$(cat /sys/class/mtd/mtd9/size)" = 1048576 ] &&
	[ "$(cat /sys/class/mtd/mtd9/flags)" = 0x0 ] || return 1
	[ -c /dev/mtd9 ] && [ "$(cat /sys/class/mtd/mtd9/writesize)" = 2048 ] || return 1
	dir=$(mktemp -d /tmp/ax53-boards.XXXXXX) || return 1
	trap 'rm -f "$dir/IPQ5018.bin" "$dir/QCN6122.bin"; rmdir "$dir"' EXIT
	# 2 KiB NAND pages. Offsets 0x1000 and 0x26800, 128 KiB per radio.
	dd if=/dev/mtd9 bs=2048 skip=2 count=64 of="$dir/IPQ5018.bin" 2>/dev/null &&
	dd if=/dev/mtd9 bs=2048 skip=77 count=64 of="$dir/QCN6122.bin" 2>/dev/null &&
	ax53_board_valid "$dir/IPQ5018.bin" &&
	ax53_board_valid "$dir/QCN6122.bin" || return 1
	# The upgrade checks always reread flash and discard both temporary copies.
	[ "$1" = check ] && return 0
	[ "$1" = publish ] && [ ! -e /tmp/ax53-boards ] && [ ! -L /tmp/ax53-boards ] || return 1
	mv "$dir" /tmp/ax53-boards || return 1
	trap - EXIT
)

ax53_board_preinit() {
	[ "$(board_name)" = tplink,archer-ax53-v1 ] || return 0
	if ax53_read_art publish; then
		echo "AX53: both ART board files verified in RAM" > /dev/kmsg
	else
		echo "AX53: ART board file preparation failed" > /dev/kmsg
	fi
}
