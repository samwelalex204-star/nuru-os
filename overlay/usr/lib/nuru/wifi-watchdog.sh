#!/bin/sh
# Nuru OS Wi-Fi watchdog: the mwifiex driver sometimes stalls (no networks, no connection).
# Every 30 s: if Wi-Fi is switched on but the radio has stalled, restart the driver.
# If restarts don't help (e.g. simply no Wi-Fi around), back off to one try per 10 minutes.
fails=0
resets=0
while sleep 30; do
  [ "$(nmcli -t -f WIFI general 2>/dev/null)" = "enabled" ] || { fails=0; continue; }
  state="$(nmcli -t -f TYPE,STATE device 2>/dev/null | awk -F: '$1=="wifi"{print $2; exit}')"
  case "$state" in
    connected) fails=0; resets=0; continue ;;
    connecting*) continue ;;
  esac
  # Not connected: does the radio still see any network?
  seen="$(nmcli -t -f SSID device wifi list --rescan yes 2>/dev/null | grep -c .)"
  if [ -z "$state" ] || [ "$state" = "unavailable" ] || [ "$seen" -eq 0 ]; then
    fails=$((fails + 1))
  else
    fails=0
    resets=0
  fi
  if [ "$fails" -ge 2 ]; then
    /usr/bin/nuru-wifi-reset >/dev/null 2>&1
    fails=0
    resets=$((resets + 1))
    if [ "$resets" -ge 3 ]; then sleep 600; else sleep 60; fi
  fi
done
