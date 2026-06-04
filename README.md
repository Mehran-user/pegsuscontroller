# Big Picture – Controller Console Layer

A Linux controller-driven input and launcher layer that turns a desktop environment into a console-like interface. It combines controller-based mouse control with window management and the Pegasus frontend.

---

# Overview

This project provides a unified system that allows a game controller to:

- Control the mouse cursor
- Perform clicks and scrolling
- Launch and focus applications using the HOME button
- Toggle between mouse mode and navigation mode
- Interface with window management through `muffinctl`

It is designed for living-room PCs, retro console setups, and Pegasus-based gaming systems.

---

# Features

- Controller-based mouse movement using analog sticks
- Scroll control via right stick
- A button mapped to left click
- Y button mapped to middle click
- HOME button behavior:
  - Single tap: launch or focus Pegasus
  - Double tap: toggle mouse mode
- Stable input handling with debounce and timing logic
- Window control integration through `muffinctl`

---

# Dependencies

## System packages

```bash
sudo apt install python3-evdev python3-uinput flatpak
```

Enable required kernel module:
```bash
sudo modprobe uinput
```
(Optional persistent load)
```bash
echo uinput | sudo tee /etc/modules-load.d/uinput.conf
```

## External tools
This project depends on muffinctl for window management.

Repository:
https://github.com/Mehran-user/muffinctl

Check installation:
```bash
which muffinctl
```

Make sure it is executable:
```bash
chmod +x ~/.local/bin/muffinctl
```

## Pegasus Frontend
Install via Flatpak:
```bash
flatpak install org.pegasus_frontend.Pegasus
```

## Python Dependencies
```bash
pip install evdev
```
Note: `uinput` is not available via pip and must be installed via system packages.

## Cinnamon
```bash
sudo apt install cinnamon-desktop-environment
```
or:
```bash
sudo apt install cinnamon-core
```

Put the script as an autostart entry.
