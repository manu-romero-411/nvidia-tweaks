#!/usr/bin/env bash
# Install or uninstall nvidia-tweaks. Usage: install.sh [install|uninstall]
set -euo pipefail

REPO="${REPO:-manu-romero-411/nvidia-tweaks}"
REF="${REF:-main}"

GROUP=nvidia-powerd
POWERD=nvidia-powerd.service
WATCHER=nvidia-powerd-watch.service
WATCHER_CONF=/etc/nvidia-powerd-watch.conf

# Mode, path in the repository and destination.
FILES=(
    "644 nvidia-tweaks.conf /etc/modprobe.d/nvidia-tweaks.conf"
    "644 60-nvidia-tweaks.rules /etc/udev/rules.d/60-nvidia-tweaks.rules"
    "755 powerd-watch/nvidia_powerd_watch.py /usr/local/bin/nvidia-powerd-watch"
    "644 powerd-watch/nvidia-powerd-watch.conf $WATCHER_CONF"
    "644 powerd-watch/nvidia-powerd-watch.service /etc/systemd/user/$WATCHER"
    "644 powerd-watch/50-nvidia-powerd-watch.rules /etc/polkit-1/rules.d/50-nvidia-powerd-watch.rules"
)

die() {
    echo "Error: $*" >&2
    exit 1
}

# Print the directory with the sources: this checkout, or a fresh download
# into $1 when the script comes from a pipe.
get_sources() {
    if [[ -f "${BASH_SOURCE[0]:-}" ]]; then
        dirname "$(realpath "${BASH_SOURCE[0]}")"
    else
        curl -fsSL "https://github.com/$REPO/archive/$REF.tar.gz" |
            tar -xz --strip-components=1 -C "$1" ||
            die "could not download $REPO ($REF)."
        echo "$1"
    fi
}

reload_system() {
    systemctl --user daemon-reload
    sudo udevadm control --reload
    if command -v update-initramfs >/dev/null; then
        sudo update-initramfs -u
    fi
}

install_all() {
    local tmp src entry mode path dest
    systemctl cat "$POWERD" >/dev/null 2>&1 ||
        die "$POWERD not found. Install the NVIDIA driver first."

    tmp="$(mktemp -d)"
    # shellcheck disable=SC2064  # Expand now: tmp is local.
    trap "rm -rf '$tmp'" EXIT
    src="$(get_sources "$tmp")"

    for entry in "${FILES[@]}"; do
        read -r mode path dest <<<"$entry"
        if [[ "$dest" == "$WATCHER_CONF" && -e "$dest" ]]; then
            echo "Keeping your $dest"
            continue
        fi
        sudo install -Dm"$mode" "$src/$path" "$dest"
    done

    sudo groupadd -rf "$GROUP"
    sudo usermod -aG "$GROUP" "$(id -un)"
    sudo systemctl disable --now "$POWERD"
    reload_system
    systemctl --user enable "$WATCHER"
    systemctl --user restart "$WATCHER"
    echo "Installed. Reboot to apply the kernel module options."
}

uninstall_all() {
    local entry dest
    # Stop the watcher first: it needs the polkit rule to stop nvidia-powerd.
    systemctl --user disable --now "$WATCHER" 2>/dev/null || true
    for entry in "${FILES[@]}"; do
        read -r _ _ dest <<<"$entry"
        sudo rm -f "$dest"
    done
    if getent group "$GROUP" >/dev/null; then
        sudo groupdel "$GROUP"
    fi
    reload_system
    echo "Uninstalled. Reboot to restore the kernel module options."
    echo "$POWERD is still disabled. To run it at boot again:"
    echo "  sudo systemctl enable --now $POWERD"
}

main() {
    [[ "$EUID" -ne 0 ]] || die "run it as your user, it calls sudo itself."
    case "${1:-install}" in
        install) install_all ;;
        uninstall) uninstall_all ;;
        *) die "unknown action '$1'. Use install or uninstall." ;;
    esac
}

main "$@"
