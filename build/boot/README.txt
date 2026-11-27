NURU OS - USB BOOT DRIVE
========================
Normal boot: the tablet's firmware starts \EFI\Boot\bootarm.efi (GRUB), which shows
the Nuru OS menu and starts Linux.

If GRUB does not start on your tablet (fallback):
 1. Download usb-linux-boot.zip from the Open Surface RT guide
    (open-rt.gitbook.io/open-surfacert, Linux > Root filesystem > Raspberry Pi OS).
 2. From it, copy its UEFI Shell file over \EFI\Boot\bootarm.efi on this drive.
    Keep everything else.
 3. Boot again. The shell runs \startup.nsh, which starts Nuru OS directly.

Login: user "nuru", password "nuru" (change it with: passwd).
