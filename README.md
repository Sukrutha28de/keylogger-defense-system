# Keylogger Defense System

Educational keylogger with real-time defense monitoring dashboard built on Ubuntu Linux.

## What it does

**Attack side** — demonstrates how keyloggers capture data:
- Keystroke logging using Linux evdev (kernel-level)
- Clipboard monitoring using xclip
- Periodic screenshot capture using Flameshot
- All three running simultaneously via Python threading

**Defense side** — detects and stops keylogger activity:
- Static detector scanning 6 system indicators
- Real-time defense monitor with live web dashboard
- Process identification (PID, user, severity)
- One-click process termination from browser

## Key Finding

Ubuntu's Wayland display server blocks userspace keylogger libraries (pynput) entirely. evdev bypasses this by reading directly from /dev/input/event2 at the kernel level. Removing users from the `input` group blocks even this approach.

## Setup (5 commands)

```bash
sudo apt install python3-venv xclip flameshot
python3 -m venv venv
source venv/bin/activate
pip install evdev pyperclip Pillow
```

## Usage

**Start defense monitor:**
```bash
python3 defense/live_monitor.py
```

**Start keylogger (in another terminal):**
```bash
python3 src/main.py
```

**Run static detector:**
```bash
python3 detection/detector.py
```

## Tech Stack

Python 3.14 | evdev | xclip | Flameshot | Python threading | HTTP server | Ubuntu 24 (Wayland)

## Disclaimer

For educational purposes only. Run only on your own machine. Do not use on others.
