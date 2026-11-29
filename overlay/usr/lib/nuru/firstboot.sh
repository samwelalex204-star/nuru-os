#!/bin/sh
# Nuru OS first boot: grow the system partition to fill the whole USB drive / storage.
set -u
ROOTDEV="$(findmnt -no SOURCE /)"
DISK="/dev/$(lsblk -no PKNAME "$ROOTDEV" | head -n1)"
PARTNUM="$(cat "/sys/class/block/$(basename "$ROOTDEV")/partition")"
echo "Nuru first boot: growing $ROOTDEV on $DISK (partition $PARTNUM)"
if [ "$(blkid -o value -s PTTYPE "$DISK")" = "gpt" ]; then
  sgdisk -e "$DISK" || true        # move the backup GPT header to the real end of the disk
fi
partprobe "$DISK" 2>/dev/null || true
growpart "$DISK" "$PARTNUM" || true
resize2fs "$ROOTDEV" || true
systemctl disable nuru-firstboot.service
exit 0
