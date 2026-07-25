#!/usr/bin/env python3
"""
Keyboard backlight controller for Axioo Pongo 725 (tuxedo_keyboard).
CLI/TUI with state persistence and restore on boot.
"""
import os, sys, json, subprocess, argparse

KBD_PATH = "/sys/devices/platform/tuxedo_keyboard/leds/rgb:kbd_backlight"
STATE_DIR = os.path.join(os.path.expanduser("~"), ".config", "kbctl")
STATE_FILE = os.path.join(STATE_DIR, "state.json")

def get_user_state_dir():
    # Use SUDO_USER's home if running via sudo, else current user
    user = os.environ.get("SUDO_USER") or os.environ.get("USER")
    if user and user != "root":
        return os.path.join("/home", user, ".config", "kbctl")
    return STATE_DIR

PRESETS = {
    "1": ("RED",      (255, 0, 0)),
    "2": ("YELLOW",   (255, 255, 0)),
    "3": ("GREEN",    (0, 255, 0)),
    "4": ("CYAN",     (0, 255, 255)),
    "5": ("BLUE",     (0, 0, 255)),
    "6": ("WHITE",    (255, 255, 255)),
    "7": ("OFF",      (0, 0, 0)),
}

def sudo_run(cmd):
    if os.geteuid() == 0:
        return subprocess.run(cmd, capture_output=True, text=True)
    return subprocess.run(["sudo"] + cmd, capture_output=True, text=True)

def read_sysfs(name):
    try:
        with open(os.path.join(KBD_PATH, name)) as f:
            return f.read().strip()
    except Exception:
        return None

def write_sysfs(name, val):
    with open(os.path.join(KBD_PATH, name), "w") as f:
        f.write(str(val))

def ensure_state_dir():
    os.makedirs(get_user_state_dir(), exist_ok=True)

def load_state():
    try:
        with open(os.path.join(get_user_state_dir(), "state.json")) as f:
            return json.load(f)
    except Exception:
        return None

def save_state(rgb, brightness):
    ensure_state_dir()
    with open(os.path.join(get_user_state_dir(), "state.json"), "w") as f:
        json.dump({"rgb": rgb, "brightness": brightness}, f)

def get_status():
    b = read_sysfs("brightness")
    rgb = read_sysfs("multi_intensity")
    return b, rgb

def apply(rgb, bright=None):
    ok, err = check_path()
    if not ok:
        sys.exit(err)
    if bright is not None:
        write_sysfs("brightness", bright)
    write_sysfs("multi_intensity", f"{rgb[0]} {rgb[1]} {rgb[2]}")
    save_state(rgb, bright if bright is not None else int(read_sysfs("brightness") or 128))
    print(f"Set RGB={rgb} brightness={bright or read_sysfs('brightness')}")

def check_path():
    if not os.path.exists(KBD_PATH):
        return False, f"Path not found: {KBD_PATH}\nLoad module: sudo modprobe tuxedo_keyboard"
    return True, ""

def restore():
    state = load_state()
    if not state:
        print("No saved state found")
        return
    ok, err = check_path()
    if not ok:
        sys.exit(err)
    rgb = state.get("rgb", (255, 255, 255))
    bright = state.get("brightness", 128)
    write_sysfs("brightness", bright)
    write_sysfs("multi_intensity", f"{rgb[0]} {rgb[1]} {rgb[2]}")
    print(f"Restored: RGB={rgb} brightness={bright}")

def interactive():
    ok, err = check_path()
    if not ok:
        sys.exit(err)
    while True:
        b, rgb = get_status()
        print(f"\nKeyboard Backlight — brightness: {b}  rgb: {rgb}\n")
        for k, (name, val) in PRESETS.items():
            print(f"  {k}) {name} {val}")
        print("  b) Set brightness")
        print("  c) Custom RGB")
        print("  r) Restore last saved")
        print("  q) Quit")
        choice = input("\nChoice: ").strip().lower()
        if choice == "q":
            break
        elif choice in PRESETS:
            apply(PRESETS[choice][1])
        elif choice == "b":
            val = input("Brightness 0-255: ").strip()
            if val.isdigit():
                write_sysfs("brightness", int(val))
                save_state(
                    tuple(map(int, (read_sysfs("multi_intensity") or "255 255 255").split())),
                    int(val)
                )
        elif choice == "c":
            try:
                r = int(input("R (0-255): "))
                g = int(input("G (0-255): "))
                b = int(input("B (0-255): "))
                apply((r, g, b))
            except Exception:
                print("Invalid input")
        elif choice == "r":
            restore()
        else:
            print("Invalid")

def main():
    parser = argparse.ArgumentParser(description="Keyboard backlight control")
    parser.add_argument("color", nargs="?", help="Preset (1-7) or custom 'r,g,b'")
    parser.add_argument("brightness", nargs="?", type=int, help="Brightness 0-255")
    parser.add_argument("--restore", action="store_true", help="Restore saved state")
    parser.add_argument("--interactive", "-i", action="store_true", help="Interactive menu")
    args = parser.parse_args()

    if args.restore:
        restore()
        return

    if args.interactive or (not args.color and not args.brightness):
        interactive()
        return

    ok, err = check_path()
    if not ok:
        sys.exit(err)

    if args.color in PRESETS:
        rgb = PRESETS[args.color][1]
    else:
        try:
            rgb = tuple(map(int, args.color.split(",")))
            if len(rgb) != 3:
                raise ValueError
        except Exception:
            sys.exit("Usage: kbctl.py <1-7|r,g,b> [brightness]")

    apply(rgb, args.brightness)

if __name__ == "__main__":
    main()