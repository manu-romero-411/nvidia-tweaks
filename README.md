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

Then run the installer as your user, and reboot. It asks for ``sudo`` when it
needs it:

```
curl -fsSL https://raw.githubusercontent.com/manu-romero-411/nvidia-tweaks/main/install.sh | bash
```

To uninstall everything:

```
curl -fsSL https://raw.githubusercontent.com/manu-romero-411/nvidia-tweaks/main/install.sh | bash -s uninstall
```

From a clone of this repository, use ``./install.sh`` and
``./install.sh uninstall``.

It installs:

* ``nvidia-tweaks.conf``: kernel module options, each one explained in the file.
  If the ``nvidia.conf`` of the driver package sets the same option, that one
  wins.
* ``60-nvidia-tweaks.rules``: creates the device nodes and enables runtime power
  management. It comes from
  [negativo17](https://github.com/negativo17/nvidia-kmod-common/blob/master/60-nvidia.rules).
* ``powerd-watch``, described below. ``nvidia-powerd`` is disabled at boot, and
  uninstalling does not enable it again.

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

The polkit rule lets members of the ``nvidia-powerd`` group start and stop that
service, and nothing else, without root. The installer adds your user to it.
Settings are in ``/etc/nvidia-powerd-watch.conf``, which is kept when you
reinstall.

Notes:

- The variable must be set when the process starts. A script that has been
  running for a while and then replaces itself with ``exec`` is not detected.
- Child processes inherit the variable, so ``nvidia-powerd`` keeps running until
  the last of them exits.
- While the service is active it owns ``nvidia-powerd``: it is stopped at login
  and whenever the last process requesting it exits.
