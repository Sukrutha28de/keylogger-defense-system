"""
detector.py
-----------
Keylogger Detection Tool — demonstrates how security professionals
identify suspicious keylogging activity on a Linux system.

Checks for:
  1. Suspicious processes reading /dev/input/* devices
  2. Processes with high file-write activity (log files)
  3. Known keylogger library imports (pynput, evdev misuse)
  4. Clipboard monitoring processes
  5. Unusual screenshot activity

EDUCATIONAL USE ONLY.
"""

import subprocess
import os
import datetime
from pathlib import Path


BANNER = """
╔══════════════════════════════════════════════════════════════╗
║          KEYLOGGER DETECTION TOOL — PBL PROJECT             ║
║                                                              ║
║  Scans for signs of keylogger activity on this system.       ║
║  Run this WHILE the keylogger is running to see detection.   ║
╚══════════════════════════════════════════════════════════════╝
"""


def now():
    return datetime.datetime.now().strftime("%H:%M:%S")


def header(title):
    print(f"\n{'=' * 60}")
    print(f"  [{now()}] CHECK: {title}")
    print(f"{'=' * 60}")


def check_input_device_readers():
    """Check which processes are reading from /dev/input/* devices."""
    header("Processes accessing /dev/input/* (keyboard devices)")
    found = False
    try:
        result = subprocess.run(
            ["fuser", "-v", "/dev/input/event2"],
            capture_output=True, text=True
        )
        output = result.stdout + result.stderr
        if output.strip():
            print(f"  [!] SUSPICIOUS — processes reading keyboard device:")
            for line in output.strip().split("\n"):
                print(f"      {line}")
            found = True
    except FileNotFoundError:
        try:
            result = subprocess.run(
                ["lsof", "/dev/input/event2"],
                capture_output=True, text=True
            )
            if result.stdout.strip():
                print(f"  [!] SUSPICIOUS — processes reading keyboard device:")
                for line in result.stdout.strip().split("\n")[:10]:
                    print(f"      {line}")
                found = True
        except FileNotFoundError:
            print("  [info] Install 'lsof' or 'psmisc' for this check")

    if not found:
        print("  [OK] No suspicious processes reading keyboard device.")
    return found


def check_suspicious_processes():
    """Look for Python processes that might be keyloggers."""
    header("Suspicious Python processes")
    found = False
    try:
        result = subprocess.run(
            ["ps", "aux"], capture_output=True, text=True
        )
        suspicious_keywords = [
            "keystroke", "keylog", "clipboard", "screenshot",
            "pynput", "evdev", "main.py"
        ]
        for line in result.stdout.split("\n"):
            if "python" in line.lower():
                for keyword in suspicious_keywords:
                    if keyword in line.lower():
                        print(f"  [!] SUSPICIOUS PROCESS:")
                        print(f"      {line.strip()}")
                        found = True
                        break
    except Exception as e:
        print(f"  [error] Could not check processes: {e}")

    if not found:
        print("  [OK] No suspicious Python processes found.")
    return found


def check_recent_log_files():
    """Check for recently modified log files that look like keylogger output."""
    header("Recently modified suspicious log files")
    found = False
    home = Path.home()

    suspicious_patterns = [
        "keystrokes", "keylog", "clipboard", "captured",
        "input_log", "keys.log", "typed"
    ]

    try:
        result = subprocess.run(
            ["find", str(home), "-name", "*.log", "-mmin", "-60",
             "-type", "f"],
            capture_output=True, text=True, timeout=10
        )
        for filepath in result.stdout.strip().split("\n"):
            if not filepath:
                continue
            fname = filepath.lower()
            for pattern in suspicious_patterns:
                if pattern in fname:
                    size = Path(filepath).stat().st_size
                    print(f"  [!] SUSPICIOUS LOG FILE:")
                    print(f"      Path: {filepath}")
                    print(f"      Size: {size} bytes")
                    try:
                        with open(filepath, "r") as f:
                            lines = f.readlines()[-3:]
                            print(f"      Last lines:")
                            for l in lines:
                                print(f"        {l.rstrip()}")
                    except Exception:
                        pass
                    found = True
                    break
    except Exception as e:
        print(f"  [error] Could not scan files: {e}")

    if not found:
        print("  [OK] No suspicious log files found.")
    return found


def check_screenshot_activity():
    """Check for recent screenshot files."""
    header("Recent screenshot activity")
    found = False
    home = Path.home()

    try:
        result = subprocess.run(
            ["find", str(home), "-name", "screenshot_*.png",
             "-mmin", "-60", "-type", "f"],
            capture_output=True, text=True, timeout=10
        )
        files = [f for f in result.stdout.strip().split("\n") if f]
        if files:
            print(f"  [!] SUSPICIOUS — {len(files)} screenshot(s) taken recently:")
            for f in files[:5]:
                size = Path(f).stat().st_size // 1024
                print(f"      {f} ({size}KB)")
            found = True
    except Exception as e:
        print(f"  [error] Could not check screenshots: {e}")

    if not found:
        print("  [OK] No suspicious screenshot activity.")
    return found


def check_clipboard_access():
    """Check for processes accessing clipboard tools."""
    header("Clipboard monitoring processes")
    found = False
    try:
        result = subprocess.run(
            ["ps", "aux"], capture_output=True, text=True
        )
        clip_tools = ["xclip", "xsel", "pyperclip", "clipboard"]
        for line in result.stdout.split("\n"):
            for tool in clip_tools:
                if tool in line.lower() and "grep" not in line:
                    print(f"  [!] SUSPICIOUS clipboard access:")
                    print(f"      {line.strip()}")
                    found = True
    except Exception as e:
        print(f"  [error] Could not check clipboard: {e}")

    if not found:
        print("  [OK] No suspicious clipboard monitoring detected.")
    return found


def check_wayland_protection():
    """Report on Wayland security status."""
    header("Display server security (Wayland/X11)")
    session = os.environ.get("XDG_SESSION_TYPE", "unknown")
    print(f"  Session type: {session}")

    if session == "wayland":
        print("  [PROTECTED] Wayland is active.")
        print("  -> Blocks userspace keyloggers (pynput, xinput)")
        print("  -> Blocks unauthorized screen capture")
        print("  -> Apps cannot see other apps' input/output")
        print("  [NOTE] Kernel-level access (evdev) can still")
        print("         bypass this if user has 'input' group")
    elif session == "x11":
        print("  [VULNERABLE] X11 is active.")
        print("  -> Any app can capture all keystrokes")
        print("  -> Any app can take screenshots")
        print("  -> No input isolation between applications")
    else:
        print(f"  [UNKNOWN] Session type: {session}")
    return session == "x11"


def generate_report(results):
    """Print summary report."""
    print(f"\n{'=' * 60}")
    print(f"  DETECTION SUMMARY — {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'=' * 60}")

    threats = sum(1 for r in results if r)
    if threats == 0:
        print("  Status: CLEAN — no keylogger indicators found.")
    else:
        print(f"  Status: {threats} INDICATOR(S) DETECTED")
        print(f"\n  Recommended actions:")
        print(f"    1. Kill suspicious processes: kill <PID>")
        print(f"    2. Remove from 'input' group: sudo gpasswd -d $USER input")
        print(f"    3. Check startup scripts: ~/.bashrc, crontab -l")
        print(f"    4. Review installed pip packages: pip list")
        print(f"    5. Switch to Wayland if on X11")

    print(f"\n{'=' * 60}\n")


def main():
    print(BANNER)

    results = []
    results.append(check_wayland_protection())
    results.append(check_input_device_readers())
    results.append(check_suspicious_processes())
    results.append(check_recent_log_files())
    results.append(check_clipboard_access())
    results.append(check_screenshot_activity())

    generate_report(results)


if __name__ == "__main__":
    main()
