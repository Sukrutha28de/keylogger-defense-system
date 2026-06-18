# Keylogger Detection & Defense System

An educational cybersecurity project that demonstrates both the attack and defense sides of keylogger threats on Linux.

## Features

**Attack side:**
- Keystroke capture using Linux evdev (kernel-level)
- Clipboard monitoring using xclip
- Periodic screenshot capture using Flameshot
- Unified controller running all three simultaneously

**Defense side:**
- Static detection tool scanning 6 system indicators
- Real-time defense monitor with live web dashboard
- Process identification (PID, user, severity)
- One-click process termination from browser

## Key Finding

Ubuntu's Wayland display server blocks userspace keylogger libraries (pynput) entirely. Kernel-level access through evdev bypasses this — removing the user from the `input` group is the fix.

## Tech Stack

Python 3.14 | evdev | xclip | Flameshot | Python threading | HTTP server | Ubuntu 24 (Wayland)

## Setup (5 commands)

```bash
sudo apt install python3-venv xclip flameshot
python3 -m venv venv
source venv/bin/activate
pip install evdev pyperclip Pillow
sudo usermod -aG input $USER  # then log out & in
```

## Usage

**Defense monitor:**
```bash
python3 defense/live_monitor.py
```

**Keylogger (for testing):**
```bash
python3 src/main.py
```

**Static detector:**
```bash
python3 detection/detector.py
```

## Disclaimer

**Educational use only.** Runs only on the user's own machine. No data is transmitted over any network. Do not use on systems you do not own.
