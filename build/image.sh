#!/bin/bash
# Build the Nuru OS root filesystem (Debian 13 armhf) and the bootable USB image.
# Needs: the kernel from build/kernel.sh in out/kernel, root, and qemu-user-static.
# Output: out/nuru-os.img (+ .xz and .sha256)
set -euo pipefail

HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(dirname "$HERE")"
OUT="$ROOT/out"
KERNEL="$OUT/kernel"
RFS="$OUT/rootfs"
IMG="$OUT/nuru-os.img"
SUITE="${SUITE:-trixie}"
MIRROR="${MIRROR:-http://deb.debian.org/debian}"
BOOT_MB=256
DTB=tegra30-microsoft-surface-rt-efi.dtb
ROOT_PARTUUID="${ROOT_PARTUUID:-$(cat /proc/sys/kernel/random/uuid)}"

log() { echo; echo "==== $*"; }
[ "$(id -u)" -eq 0 ] || { echo "Run as root (sudo)."; exit 1; }
[ -f "$KERNEL/zImage" ] || { echo "Build the kernel first: build/kernel.sh"; exit 1; }

log "Installing build tools"
apt-get update -q
apt-get install -y -q mmdebstrap qemu-user-static binfmt-support debian-archive-keyring \
  dosfstools mtools gdisk e2fsprogs xz-utils rsync
update-binfmts --enable qemu-arm 2>/dev/null || true

# ---------------------------------------------------------------- base system
CORE_PACKAGES=(
  systemd-sysv udev dbus dbus-user-session polkitd sudo locales tzdata ca-certificates
  kmod iproute2 iputils-ping less nano curl psmisc procps util-linux e2fsprogs
  dosfstools gdisk parted rsync cloud-guest-utils zram-tools systemd-timesyncd
  network-manager wpasupplicant firmware-libertas
  pipewire pipewire-pulse wireplumber alsa-utils
  labwc foot python3 python3-gi gir1.2-gtk-3.0 librsvg2-common fonts-dejavu-core
  adwaita-icon-theme xdg-user-dirs brightnessctl
  mpv python3-venv python3-pip python3-requests python3-certifi
  thunar ristretto audacious
  grub-efi-arm-bin grub-common
  # Documents: Word / Excel / PowerPoint (LibreOffice), PDF, text, archives
  libreoffice-writer libreoffice-calc libreoffice-impress libreoffice-gtk3
  evince mousepad xarchiver unzip zip
  shared-mime-info desktop-file-utils xdg-utils
  # Fonts that match Microsoft Office layouts (Arial/Times/Courier, Calibri, Cambria)
  fonts-liberation2 fonts-crosextra-carlito fonts-crosextra-caladea
)
# Tried one by one; the image still builds if one is missing from the archive.
OPTIONAL_PACKAGES=(
  gir1.2-gtklayershell-0.1 wlrctl wvkbd quickjs firmware-misc-nonfree 7zip
)

log "Creating Debian $SUITE armhf root filesystem (slow: runs under emulation)"
rm -rf "$RFS"
mmdebstrap --architectures=armhf --variant=minbase --mode=root \
  --keyring=/usr/share/keyrings/debian-archive-keyring.gpg \
  --components="main contrib non-free non-free-firmware" \
  --dpkgopt='path-exclude=/usr/share/doc/*' \
  --dpkgopt='path-include=/usr/share/doc/*/copyright' \
  --dpkgopt='path-exclude=/usr/share/man/*' \
  --dpkgopt='path-exclude=/usr/share/info/*' \
  --dpkgopt='path-exclude=/usr/share/locale/*' \
  --dpkgopt='path-include=/usr/share/locale/en*' \
  --dpkgopt='path-include=/usr/share/locale/sw*' \
  --dpkgopt='path-include=/usr/share/locale/locale.alias' \
  --aptopt='APT::Install-Recommends "false"' \
  --include="$(IFS=,; echo "${CORE_PACKAGES[*]}")" \
  "$SUITE" "$RFS" "$MIRROR"

# ---------------------------------------------------------------- chroot helpers
mount_chroot() {
  mount -t proc proc "$RFS/proc"
  mount -t sysfs sys "$RFS/sys"
  mount --bind /dev "$RFS/dev"
  mount --bind /dev/pts "$RFS/dev/pts"
  cp /etc/resolv.conf "$RFS/etc/resolv.conf"
}
umount_chroot() {
  for m in dev/pts dev sys proc; do umount -l "$RFS/$m" 2>/dev/null || true; done
}
trap umount_chroot EXIT
in_chroot() { chroot "$RFS" /usr/bin/env DEBIAN_FRONTEND=noninteractive LC_ALL=C "$@"; }
mount_chroot
# mmdebstrap empties the package lists when it finishes; fetch them again.
in_chroot apt-get update -q

log "Optional packages"
MISSING=()
for pkg in "${OPTIONAL_PACKAGES[@]}"; do
  in_chroot apt-get install -y -q --no-install-recommends "$pkg" || MISSING+=("$pkg")
done
log "Web browser"
if in_chroot apt-get install -y -q --no-install-recommends chromium; then
  BROWSER=chromium
elif in_chroot apt-get install -y -q --no-install-recommends firefox-esr; then
  BROWSER=firefox-esr
else
  BROWSER=none; MISSING+=(browser)
fi

log "Nuru OS files"
rsync -a "$ROOT/overlay/" "$RFS/"
chmod 440 "$RFS/etc/sudoers.d/nuru"
chmod +x "$RFS"/usr/bin/nuru-* "$RFS/usr/lib/nuru/firstboot.sh"

log "System settings"
echo "en_US.UTF-8 UTF-8" > "$RFS/etc/locale.gen"
in_chroot locale-gen
echo 'LANG=en_US.UTF-8' > "$RFS/etc/default/locale"
ln -sf /usr/share/zoneinfo/Africa/Dar_es_Salaam "$RFS/etc/localtime"
echo "Africa/Dar_es_Salaam" > "$RFS/etc/timezone"
cat > "$RFS/etc/fstab" <<EOF
LABEL=NURU_ROOT  /     ext4   defaults,noatime,commit=60  0 1
tmpfs            /tmp  tmpfs  defaults,nosuid,nodev,size=256M  0 0
EOF
mkdir -p "$RFS/etc/systemd/journald.conf.d"
cat > "$RFS/etc/systemd/journald.conf.d/nuru.conf" <<EOF
[Journal]
Storage=volatile
RuntimeMaxUse=32M
EOF

log "User nuru (password nuru)"
in_chroot useradd -m -s /bin/bash -G sudo,video,audio,input,render,netdev nuru 2>/dev/null \
  || in_chroot useradd -m -s /bin/bash -G sudo,video,audio,input nuru
echo "nuru:nuru" | in_chroot chpasswd
in_chroot passwd -l root

log "YouTube engine (yt-dlp + JavaScript helper)"
in_chroot python3 -m venv --system-site-packages /opt/nuru/venv
in_chroot /opt/nuru/venv/bin/pip install --no-cache-dir yt-dlp yt-dlp-ejs
in_chroot chown -R nuru:nuru /opt/nuru/venv
in_chroot ln -sf /opt/nuru/venv/bin/yt-dlp /usr/local/bin/yt-dlp
if ! in_chroot sh -c 'command -v qjs' >/dev/null; then
  echo "WARNING: quickjs missing; YouTube may fail. Removing the --js-runtimes setting."
  : > "$RFS/etc/yt-dlp.conf"
fi

in_chroot update-desktop-database -q /usr/share/applications || true
in_chroot update-mime-database /usr/share/mime || true

log "Services"
in_chroot systemctl enable NetworkManager systemd-timesyncd zramswap || true
in_chroot systemctl disable apt-daily.timer apt-daily-upgrade.timer e2scrub_reap.service 2>/dev/null || true
in_chroot systemctl set-default multi-user.target

log "Kernel modules"
KREL="$(cat "$KERNEL/release")"
mkdir -p "$RFS/usr/lib/modules"
cp -a "$KERNEL/modules/lib/modules/$KREL" "$RFS/usr/lib/modules/"
in_chroot depmod -a "$KREL"

log "GRUB for 32-bit ARM UEFI"
cp "$HERE/boot/grub-embed.cfg" "$RFS/tmp/grub-embed.cfg"
in_chroot grub-mkstandalone -O arm-efi -o /tmp/bootarm.efi \
  --modules="part_gpt part_msdos fat ext2 normal configfile linux fdt echo test" \
  "boot/grub/grub.cfg=/tmp/grub-embed.cfg"
cp "$RFS/tmp/bootarm.efi" "$OUT/bootarm.efi"

log "Installed package check"
for pkg in labwc mpv libreoffice-writer libreoffice-calc libreoffice-impress evince thunar \
           network-manager pipewire grub-efi-arm-bin "${OPTIONAL_PACKAGES[@]}" chromium firefox-esr; do
  printf '  %-28s %s\n' "$pkg" "$(in_chroot dpkg-query -W -f='${Version}' "$pkg" 2>/dev/null || echo MISSING)"
done

log "Cleaning up"
in_chroot apt-get clean
rm -rf "$RFS"/var/lib/apt/lists/* "$RFS"/tmp/* "$RFS"/var/cache/apt/*.bin
: > "$RFS/etc/machine-id"
rm -f "$RFS/var/lib/dbus/machine-id"
echo "nameserver 1.1.1.1" > "$RFS/etc/resolv.conf"
{
  echo "BUILD_DATE=\"$(date -u +%Y-%m-%d)\""
  echo "KERNEL=\"$KREL\""
  echo "BROWSER=\"$BROWSER\""
  echo "MISSING_PACKAGES=\"${MISSING[*]:-}\""
} >> "$RFS/etc/nuru-release"
umount_chroot
trap - EXIT

# ---------------------------------------------------------------- disk image
log "Building disk image"
ROOT_USED_MB=$(du -sm "$RFS" | cut -f1)
ROOT_MB=$(( ROOT_USED_MB * 115 / 100 + 400 ))
TOTAL_MB=$(( 1 + BOOT_MB + ROOT_MB + 1 ))
echo "rootfs uses ${ROOT_USED_MB} MB; partition ${ROOT_MB} MB; image ${TOTAL_MB} MB"
rm -f "$IMG" "$OUT/boot.part" "$OUT/root.part"
truncate -s "${TOTAL_MB}M" "$IMG"
sgdisk -Z "$IMG" >/dev/null
sgdisk -n 1:2048:+${BOOT_MB}M -t 1:EF00 -c 1:NURU_BOOT \
       -n 2:0:0 -t 2:8300 -c 2:NURU_ROOT -u 2:"$ROOT_PARTUUID" "$IMG"
start_of() { sgdisk -i "$1" "$IMG" | awk '/First sector/{print $3}'; }
size_of()  { sgdisk -i "$1" "$IMG" | awk '/Partition size/{print $3}'; }

# Boot partition (FAT32): GRUB + kernel + device tree, all in \EFI\Boot
sed "s/@ROOT_PARTUUID@/$ROOT_PARTUUID/g" "$HERE/boot/grub.cfg.in" > "$OUT/grub.cfg"
sed "s/@ROOT_PARTUUID@/$ROOT_PARTUUID/g" "$HERE/boot/startup.nsh.in" > "$OUT/startup.nsh"
BOOT_SECTORS=$(size_of 1)
mkfs.vfat -F 32 -n NURUBOOT -C "$OUT/boot.part" $(( BOOT_SECTORS / 2 ))
export MTOOLS_SKIP_CHECK=1
mmd -i "$OUT/boot.part" ::/EFI ::/EFI/Boot
mcopy -i "$OUT/boot.part" "$OUT/bootarm.efi" ::/EFI/Boot/bootarm.efi
mcopy -i "$OUT/boot.part" "$OUT/grub.cfg" ::/EFI/Boot/grub.cfg
mcopy -i "$OUT/boot.part" "$KERNEL/zImage" ::/EFI/Boot/zImage
mcopy -i "$OUT/boot.part" "$KERNEL/$DTB" ::/EFI/Boot/$DTB
mcopy -i "$OUT/boot.part" "$OUT/startup.nsh" ::/startup.nsh
mcopy -i "$OUT/boot.part" "$HERE/boot/README.txt" ::/README.txt
dd if="$OUT/boot.part" of="$IMG" bs=512 seek="$(start_of 1)" conv=notrunc status=none

# System partition (ext4), filled straight from the rootfs folder
ROOT_SECTORS=$(size_of 2)
mkfs.ext4 -q -F -L NURU_ROOT -d "$RFS" "$OUT/root.part" $(( ROOT_SECTORS / 2 ))K
dd if="$OUT/root.part" of="$IMG" bs=4M seek=$(( $(start_of 2) * 512 )) oflag=seek_bytes \
  conv=notrunc,sparse status=none
rm -f "$OUT/boot.part" "$OUT/root.part"

log "Compressing"
xz -T0 -6 -k -f "$IMG"
( cd "$OUT" && sha256sum nuru-os.img.xz > nuru-os.img.xz.sha256 )
log "Done"
cat "$RFS/etc/nuru-release"
ls -la "$OUT"/nuru-os.img*
