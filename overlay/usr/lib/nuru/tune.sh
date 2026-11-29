#!/bin/sh
# Nuru OS: CPU speed policy at boot. "schedutil" jumps to full speed as soon as there is
# work and drops back when idle; fall back to "performance" if it is not available.
for pol in /sys/devices/system/cpu/cpufreq/policy*; do
  [ -d "$pol" ] || continue
  if grep -qw schedutil "$pol/scaling_available_governors" 2>/dev/null; then
    echo schedutil > "$pol/scaling_governor"
  else
    echo performance > "$pol/scaling_governor" 2>/dev/null || true
  fi
done
# Bring every CPU core online (some can start parked)
for c in /sys/devices/system/cpu/cpu[1-9]*/online; do
  [ -f "$c" ] && echo 1 > "$c" 2>/dev/null
done
exit 0
