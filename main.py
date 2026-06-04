#!/usr/bin/env python3

import subprocess
import threading
import time
import evdev
import uinput

from evdev import InputDevice, list_devices
from select import select

# =========================================================
# CONFIG
# =========================================================

PEGASUS_COMMAND = [
    "/usr/bin/flatpak",
    "run",
    "--branch=stable",
    "--arch=x86_64",
    "--command=/app/bin/pegasus-fe",
    "org.pegasus_frontend.Pegasus"
]

SCAN_INTERVAL = 2.0

MAX_SPEED = 4
SCROLL_SPEED = 6
DEADZONE = 0.15
UPDATE_RATE = 0.005

HOME_WINDOW = 0.35  # double tap window

# =========================================================
# STATE
# =========================================================

mouse_mode = False

left_x = 0
left_y = 0
right_y = 0

rt_pressed = False
a_pressed = False

axis_info = {}

# HOME handling state (FIXED MODEL)
HOME_PENDING = False
HOME_LAST_TIME = 0

# =========================================================
# PEGASUS (muffinctl)
# =========================================================

def get_pegasus_window_id():
    result = subprocess.run(
        ["muffinctl", "list"],
        capture_output=True,
        text=True
    )

    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) < 3:
            continue

        win_id = parts[0]
        title = " ".join(parts[2:])

        if "Pegasus" in title:
            return win_id

    return None


def pegasus_running():
    return get_pegasus_window_id() is not None


def focus_pegasus():
    win_id = get_pegasus_window_id()
    if win_id:
        subprocess.run(["muffinctl", "activate", win_id])


def launch_pegasus():
    subprocess.Popen(PEGASUS_COMMAND)

# =========================================================
# INPUT HELPERS
# =========================================================

def normalize(code, value):
    info = axis_info.get(code)
    if not info:
        return 0.0

    center = (info.min + info.max) / 2
    half_range = (info.max - info.min) / 2
    if half_range == 0:
        return 0.0

    return (value - center) / half_range


def apply_deadzone(val):
    return 0 if abs(val) < DEADZONE else val


def update_left(ui):
    ui.emit(uinput.BTN_LEFT, 1 if (rt_pressed or a_pressed) else 0)

# =========================================================
# CONTROLLER
# =========================================================

def wait_for_controller():
    print("Waiting for Xbox controller...")
    while True:
        for path in list_devices():
            dev = InputDevice(path)
            if "Xbox" in dev.name:
                print("Connected:", dev.name)
                return dev
        time.sleep(1)

# =========================================================
# CONTROLLER LOOP
# =========================================================

def controller_loop(ui):
    global mouse_mode
    global left_x, left_y, right_y
    global rt_pressed, a_pressed
    global axis_info

    global HOME_PENDING, HOME_LAST_TIME

    while True:
        device = wait_for_controller()
        axis_info = {}

        caps = device.capabilities()
        for code, absinfo in caps.get(evdev.ecodes.EV_ABS, []):
            axis_info[code] = absinfo

        try:
            for event in device.read_loop():

                # =================================================
                # ANALOG
                # =================================================
                if event.type == evdev.ecodes.EV_ABS:

                    if event.code == evdev.ecodes.ABS_X:
                        left_x = normalize(event.code, event.value)

                    if event.code == evdev.ecodes.ABS_Y:
                        left_y = normalize(event.code, event.value)

                    if event.code == evdev.ecodes.ABS_RZ:
                        right_y = normalize(event.code, event.value)

                    if not mouse_mode:
                        continue

                    if event.code == evdev.ecodes.ABS_GAS:
                        rt_pressed = normalize(event.code, event.value) > 0.2
                        update_left(ui)

                    if event.code == evdev.ecodes.ABS_BRAKE:
                        ui.emit(
                            uinput.BTN_RIGHT,
                            1 if normalize(event.code, event.value) > 0.2 else 0
                        )

                # =================================================
                # BUTTONS
                # =================================================
                if event.type == evdev.ecodes.EV_KEY:

                    # -----------------------------
                    # HOME BUTTON (FIXED DOUBLE TAP SYSTEM)
                    # -----------------------------
                    if event.code in (evdev.ecodes.BTN_MODE, evdev.ecodes.KEY_MODE) and event.value == 1:

                        now = time.time()

                        # DOUBLE TAP → toggle mouse mode immediately
                        if HOME_PENDING and (now - HOME_LAST_TIME <= HOME_WINDOW):
                            HOME_PENDING = False
                            mouse_mode = not mouse_mode
                            print("Mouse mode ON" if mouse_mode else "Listening mode")
                            continue

                        # FIRST TAP → start waiting window
                        HOME_PENDING = True
                        HOME_LAST_TIME = now

                        def resolve_single_tap():
                            global HOME_PENDING

                            time.sleep(HOME_WINDOW)

                            if HOME_PENDING:
                                HOME_PENDING = False

                                if pegasus_running():
                                    focus_pegasus()
                                else:
                                    launch_pegasus()

                        threading.Thread(target=resolve_single_tap, daemon=True).start()
                        continue

                    if not mouse_mode:
                        continue

                    # A = left click
                    if event.code == evdev.ecodes.BTN_SOUTH:
                        a_pressed = event.value == 1
                        update_left(ui)

                    # Y = middle click
                    if event.code == evdev.ecodes.BTN_NORTH:
                        ui.emit(uinput.BTN_MIDDLE, event.value)

        except OSError:
            print("Controller disconnected.")
            time.sleep(1)

# =========================================================
# MOUSE LOOP
# =========================================================

def mouse_loop(ui):
    scroll_timer = 0

    while True:

        if mouse_mode:

            mx = apply_deadzone(left_x)
            my = apply_deadzone(left_y)

            dx = int(mx * MAX_SPEED)
            dy = int(my * MAX_SPEED)

            if dx:
                ui.emit(uinput.REL_X, dx)
            if dy:
                ui.emit(uinput.REL_Y, dy)

            sy = apply_deadzone(right_y)

            if sy != 0:
                delay = max(0.01, 1 / (abs(sy) * SCROLL_SPEED + 0.01))
                scroll_timer += UPDATE_RATE

                if scroll_timer >= delay:
                    ui.emit(uinput.REL_WHEEL, -1 if sy > 0 else 1)
                    scroll_timer = 0
            else:
                scroll_timer = 0

            ui.syn()

        time.sleep(UPDATE_RATE)

# =========================================================
# MAIN
# =========================================================

def main():
    ui = uinput.Device([
        uinput.REL_X,
        uinput.REL_Y,
        uinput.REL_WHEEL,
        uinput.BTN_LEFT,
        uinput.BTN_RIGHT,
        uinput.BTN_MIDDLE,
    ])

    threading.Thread(target=controller_loop, args=(ui,), daemon=True).start()
    mouse_loop(ui)


if __name__ == "__main__":
    main()