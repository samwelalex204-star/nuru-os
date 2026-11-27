# Nuru OS login profile
[ -n "$BASH_VERSION" ] && [ -f "$HOME/.bashrc" ] && . "$HOME/.bashrc"
export PATH="$HOME/.local/bin:$PATH"
mkdir -p "$HOME/.cache"
# Auto-start the Nuru desktop on the tablet screen (tty1). Other consoles stay text.
if [ -z "$WAYLAND_DISPLAY" ] && [ "$(tty)" = "/dev/tty1" ] && ! grep -q nuru.nodesktop /proc/cmdline; then
  exec nuru-session >"$HOME/.cache/nuru-session.log" 2>&1
fi
