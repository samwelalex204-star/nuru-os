NURU OS - USB BOOT DRIVE
========================
The tablet's firmware starts \EFI\Boot\bootarm.efi (the UEFI Shell). The shell runs
\startup.nsh, which starts the Linux kernel (zImage) with the Surface RT device tree.

Drive layout (required by the Surface RT firmware):
  MBR partition table, partition 1 = W95 FAT32 (LBA, type 0x0C), active
  partition 2 = Linux ext4 (Nuru OS system)

Login: user "nuru", password "nuru" (change it with: passwd).
