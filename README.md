# nvidia-tweaks

NVIDIA driver configuration for my laptop, plus ``powerd-watch``, a small
service that runs ``nvidia-powerd`` only when a game needs it.

Forked from [ventureoo/nvidia-tweaks](https://github.com/ventureoo/nvidia-tweaks)
by Vasiliy Stelmachenok. Special thanks to him! :) The original README covers
many topics that do not apply here, such as hybrid graphics, X11 and older
drivers.

## Tested on

* **Model**: ASUS TUF A15 FA507NVR
* **CPU**: AMD Ryzen 7 7435HS (no integrated GPU)
* **GPU**: NVIDIA GeForce RTX 4060 Laptop, 8 GB of VRAM
* **System**: Debian 13, KDE Plasma 6.3 on Wayland
* **Driver**: 620 branch, with the open kernel modules

The NVIDIA GPU is the only one in this laptop, so it always drives the screen
and there is no PRIME setup.

## Installation

Install the driver from a package repository, not from the ``.run`` file. Debian
13 only packages the 550 branch, so for 620 use
[NVIDIA's repository](https://docs.nvidia.com/datacenter/tesla/driver-installation-guide/620/).

Then copy the configuration and reboot:

```
git clone https://github.com/manu-romero-411/nvidia-tweaks.git
cd nvidia-tweaks
sudo cp nvidia-tweaks.conf /etc/modprobe.d/
sudo cp 60-nvidia.rules /etc/udev/rules.d/
sudo update-initramfs -u
```

* ``nvidia-tweaks.conf`` sets the kernel module options. Each one is explained in
  the file.
* ``60-nvidia.rules`` creates the device nodes and enables runtime power
  management. It comes from
  [negativo17](https://github.com/negativo17/nvidia-kmod-common/blob/master/60-nvidia.rules).

Guides for older drivers recommend options that are no longer needed with 620:

| Option | In the 620 branch |
| --- | --- |
| ``nvidia_drm.modeset=1``, ``nvidia_drm.fbdev=1`` | Enabled by default |
| ``NVreg_PreserveVideoMemoryAllocations=1`` | Enabled by default through kernel suspend notifiers |
| ``NVreg_DynamicPowerManagement=0x02`` | Default on Ampere and newer laptops |
| ``NVreg_RegistryDwords=RMIntrLockingMode=1`` | Enabled by default where supported |
| ``NVreg_EnableGpuFirmware`` | The open modules always use the GSP firmware |
| ``NVreg_UsePageAttributeTable=1`` | Removed |

## GPU power limit and stutter

``nvidia-powerd`` provides Dynamic Boost, which shifts power between the CPU and
the GPU. On this laptop:

| ``nvidia-powerd`` | GPU power limit | Result |
| --- | --- | --- |
| Stopped | 80 W | Smooth |
| Running | Up to 140 W | Stutter, very noticeable in RetroArch |

It still happens with the 620 branch, and
[other users report it too](https://forums.developer.nvidia.com/t/nvidia-powerd-service-causes-microstutters/370960).
In KWin 6.3, forcing triple buffering with
``KWIN_DRM_DISABLE_TRIPLE_BUFFERING=0`` makes it worse.

## powerd-watch

``powerd-watch`` does not fix the stutter: it limits it to the games that need
the extra power. It is a user service that keeps ``nvidia-powerd`` stopped and
runs it only while a process started with ``NVIDIA_POWERD=1`` is alive:

```
NVIDIA_POWERD=1 some-heavy-game
```

In Steam, set the launch options to ``NVIDIA_POWERD=1 %command%``.

To install it, from the root of this repository:

```
sudo install -Dm755 powerd-watch/nvidia_powerd_watch.py /usr/local/bin/nvidia-powerd-watch
sudo install -Dm644 powerd-watch/nvidia-powerd-watch.conf -t /etc/
sudo install -Dm644 powerd-watch/nvidia-powerd-watch.service -t /etc/systemd/user/
sudo install -Dm644 powerd-watch/50-nvidia-powerd-watch.rules -t /etc/polkit-1/rules.d/
sudo groupadd -rf nvidia-powerd
sudo usermod -aG nvidia-powerd "$USER"
sudo systemctl disable --now nvidia-powerd
systemctl --user daemon-reload
systemctl --user enable --now nvidia-powerd-watch
```

The polkit rule lets members of the ``nvidia-powerd`` group start and stop that
service, and nothing else, without root. Settings are in
``/etc/nvidia-powerd-watch.conf``.

Notes:

- The variable must be set when the process starts. A script that has been
  running for a while and then replaces itself with ``exec`` is not detected.
- Child processes inherit the variable, so ``nvidia-powerd`` keeps running until
  the last of them exits.
- While the service is active it owns ``nvidia-powerd``: it is stopped at login
  and whenever the last process requesting it exits.
