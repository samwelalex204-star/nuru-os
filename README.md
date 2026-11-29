# Nuru OS

Our own touch operating system for the **Microsoft Surface RT** (Tegra 3, 2 GB RAM, Windows RT 8.1).
*Nuru* means "light" in Swahili.

- **Nuru Shell**: a home screen of big touch tiles and a top bar (Home, open apps, close, keyboard, Wi-Fi, battery, power)
- **Nuru Tube**: a light YouTube app. Shows a progress line while it fetches the video, then plays a single 360p H.264 file, which is cheapest for this chip. An **Audio only** mode plays songs in a now-playing bar
- **Quick settings** (tap Wi-Fi/battery in the bar): brightness, volume, Wi-Fi, rotate, screenshot, keyboard, wallpaper, screen off
- **8 wallpapers**, or use your own photo
- **PIN lock screen** (Settings → Security) at start-up, on screen wake, and from the power menu; change the account password there too
- **Online Nuru OS updates** (Settings → Updates): new Nuru builds download and install over Wi-Fi (apps, settings, kernel, new packages), with no reflashing
- **Wi-Fi fixes**: Marvell deep sleep and power save off, endless auto-reconnect, a watchdog that restarts the stalled driver, and a Restart Wi-Fi button
- **System updates** (Settings → Updates): check and install Debian security and app updates, with live progress
- **Edge swipes**: up from the bottom = Home, down from the top = quick settings, from the left = next app, from the right = open apps
- **Clock**: alarms (they ring even when the app is closed, with snooze), timer and stopwatch
- **Calendar** with event reminders (notification + chime)
- **Weather**: current weather and 7-day forecast for any town (Open-Meteo, no account)
- **Email**: Claws Mail (Gmail, Outlook, Yahoo and others)
- **Nuru Store**: install or remove 20 hand-picked apps and games without a password
- **All apps** drawer with search, including apps added from the Store
- **Date & time** (Settings): automatic time, time zone, set date/time by hand, 24-hour clock
- **Boot logo**: Nuru sun, name and progress bar while it starts
- **On-screen keyboard pops up by itself** in text boxes (Squeekboard), with the keyboard button as a fallback
- Low-battery alerts; the power button and 3 minutes without touch turn the screen off
- **Speed**: CPU speed policy, compressed RAM swap, quiet fast boot, no animations, Chromium low-end mode
- **Nuru Settings**: Wi-Fi, brightness, volume, English / Kiswahili, YouTube engine update, storage, about, install to tablet
- **Documents**: LibreOffice opens and saves Word (.docx/.doc), Excel (.xlsx/.xls/.csv) and PowerPoint (.pptx/.ppt) files, saving in Microsoft formats by default. Includes fonts that match Office layouts
- PDF viewer (Evince), text editor (Mousepad), zip/rar/7z archives (Xarchiver)
- Browser (Chromium or Firefox ESR), music (Audacious), files (Thunar), photos (Ristretto), terminal (foot)

Under the hood: Open Surface RT's Linux kernel (grate-linux) and Debian 13 (armhf), with the labwc Wayland compositor using software rendering.

## Get the image

Each push to `main` makes GitHub Actions build the image. When it finishes, download `nuru-os.img.xz` from **Releases**. The build takes about 1 to 2 hours.

## Install on the tablet (one 8 GB flash drive)

1. **Back up Windows RT.** On the tablet, create a recovery drive on the flash drive, then copy all its files to a folder on your PC. To restore later, copy that folder onto any FAT32 flash drive.
2. **Unlock.** Turn off Secure Boot with Yahallo, following the Open Surface RT guide: https://open-rt.gitbook.io/open-surfacert
3. **Write Nuru OS.** On your PC, write `nuru-os.img.xz` to the flash drive with [balenaEtcher](https://etcher.balena.io/) or Rufus. Etcher reads `.xz` directly.
4. **Boot.** Plug the flash drive into the tablet. Hold **Volume Down**, press **Power**, and let go when the Surface logo appears. The tablet boots from USB.
5. **First start.** The first boot grows the system to fill the drive, so it takes longer. Log in as `nuru`, password `nuru`. Connect Wi-Fi in Settings.
6. **Optional: install to the tablet.** Settings → *Install to tablet* copies Nuru OS onto the internal storage. **This erases Windows RT.**

The drive uses an MBR partition table with an active FAT32 boot partition, which the Surface RT firmware requires.

## Update a tablet that already runs Nuru OS

Settings → Updates → **Check for Nuru updates**. Tablets on build 6 or older need this command once in Terminal; after that, use Settings:

```bash
curl -fsSL https://raw.githubusercontent.com/samwelalex204-star/nuru-os/main/overlay/usr/bin/nuru-os-update -o /tmp/nuru-os-update && sudo bash /tmp/nuru-os-update install
```

## Build it yourself (Ubuntu or WSL2 on Windows)

```bash
build/build-all.sh          # kernel, then root filesystem + image (needs sudo and internet)
# result: out/nuru-os.img.xz
```

## Layout

| Path | What it is |
| --- | --- |
| `overlay/` | Files copied into the system: Nuru apps (`usr/share/nuru`), launchers, session and config |
| `build/uefi-shell.sh` | Builds the EDK2 UEFI Shell for 32-bit ARM (the boot program) |
| `build/kernel.sh` | Builds the Surface RT kernel + device tree + modules |
| `build/nuru-kernel.config` | Kernel options Nuru adds (EFI boot, zram, Wi-Fi, systemd needs) |
| `build/image.sh` | Builds Debian armhf, adds Nuru, makes the bootable GPT image |
| `build/boot/` | UEFI Shell boot script (startup.nsh) and drive README |
| `tools/make_assets.py` | Regenerates icons, logo and wallpaper |

## Known limits

- For the best speed, use *Install to tablet*: the internal storage is much faster than a USB stick.
- Bluetooth, microphones and cameras don't work yet on Linux for this tablet.
- Booting through UEFI uses one CPU core, so expect 360p video. Faster APX boot is a later phase.
- The kernel and device tree come from the Open Surface RT community tree, which hasn't been tested on every Surface RT.
