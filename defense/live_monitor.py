"""
live_monitor.py — Real-time keylogger defense monitor.
Dashboard at http://localhost:8888
EDUCATIONAL USE ONLY.
"""

import subprocess, os, time, json, threading, datetime
from pathlib import Path
from http.server import HTTPServer, BaseHTTPRequestHandler

SCAN_INTERVAL = 3
WEB_PORT = 8888
HOME = Path.home()
SUSPICIOUS_KEYWORDS = ["keylog","keystroke","pynput","keycapture","keyrecord","logkeys"]
alerts = []
alert_lock = threading.Lock()
scan_count = 0
start_time = datetime.datetime.now()


def add_alert(category, severity, process_name, pid, user, reason, risk):
    with alert_lock:
        for a in alerts:
            if a["pid"] == pid and a["category"] == category and a["status"] == "active":
                return
        alert = {
            "id": len(alerts)+1,
            "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "category": category, "severity": severity,
            "process": process_name, "pid": pid, "user": user,
            "reason": reason, "risk": risk, "status": "active"
        }
        alerts.append(alert)
        icon = "🔴" if severity == "high" else "🟡"
        print(f"  {icon} [{alert['time'].split(' ')[1]}] {severity.upper()}: {reason}")


def scan_keyboard_devices():
    devices = list(Path("/dev/input/").glob("event*"))
    for dev in devices:
        try:
            r = subprocess.run(["fuser", str(dev)], capture_output=True, text=True, timeout=3)
            raw = (r.stdout + r.stderr).replace(str(dev)+":", "").strip()
            if not raw: continue
            for token in raw.split():
                pid = "".join(c for c in token if c.isdigit())
                if not pid: continue
                try:
                    r2 = subprocess.run(["ps","-p",pid,"-o","comm=,user="],
                                        capture_output=True, text=True, timeout=2)
                    info = r2.stdout.strip()
                except:
                    info = ""
                skip = ["gnome-shell","xorg","xwayland","mutter","kwin","gdm",
                        "sddm","fuser","live_monitor","monitor"]
                if any(x in info.lower() for x in skip): continue
                if "python" in info.lower():
                    parts = info.split()
                    proc = parts[0] if parts else "python3"
                    user = parts[1] if len(parts) > 1 else os.environ.get("USER","unknown")
                    add_alert("Keyboard device access","high",proc,pid,user,
                              f"Python process (PID {pid}) reading {dev}",
                              "All keystrokes captured — passwords, credentials at risk")
        except: continue


def scan_suspicious_processes():
    try:
        r = subprocess.run(["ps","aux"], capture_output=True, text=True, timeout=5)
        for line in r.stdout.splitlines():
            lower = line.lower()
            if "live_monitor" in lower or "detector" in lower: continue
            for kw in SUSPICIOUS_KEYWORDS:
                if kw in lower and "python" in lower:
                    parts = line.split()
                    pid = parts[1] if len(parts) > 1 else "unknown"
                    user = parts[0] if parts else "unknown"
                    cmd = " ".join(parts[10:])[:50] if len(parts) > 10 else "python3"
                    if pid.isdigit():
                        add_alert("Suspicious process","high",cmd,pid,user,
                                  f"Keylogger process running: {kw} (PID {pid})",
                                  "Capturing keystrokes, clipboard, and screenshots")
                    break
    except: pass


def scan_main_py():
    """Specifically look for main.py keylogger."""
    try:
        r = subprocess.run(["ps","aux"], capture_output=True, text=True, timeout=5)
        for line in r.stdout.splitlines():
            lower = line.lower()
            if "main.py" in lower and "python" in lower and "live_monitor" not in lower:
                parts = line.split()
                pid = parts[1] if len(parts) > 1 else "unknown"
                user = parts[0] if parts else "unknown"
                if pid.isdigit():
                    add_alert("Keylogger running","high","main.py",pid,user,
                              f"Keylogger main.py running (PID {pid})",
                              "All three capture modules active — keystrokes, clipboard, screenshots")
    except: pass


def scan_suspicious_files():
    patterns = ["keystrokes","keylog","clipboard","captured_keys"]
    try:
        r = subprocess.run(["find",str(HOME),"-maxdepth","5","-name","*.log",
                            "-mmin","-5","-type","f"],
                           capture_output=True, text=True, timeout=8)
        for fp in r.stdout.strip().splitlines():
            if not fp: continue
            for pat in patterns:
                if pat in fp.lower():
                    try:
                        sz = Path(fp).stat().st_size
                        if sz > 10:
                            add_alert("Suspicious log file","medium","filesystem","-",
                                      os.environ.get("USER","unknown"),
                                      f"Log file modified: {Path(fp).name} ({sz} bytes)",
                                      "Contains captured keystrokes or clipboard data")
                    except: pass
                    break
    except: pass
    try:
        r = subprocess.run(["find",str(HOME),"-maxdepth","6","-name","screenshot_*.png",
                            "-mmin","-5","-type","f"],
                           capture_output=True, text=True, timeout=8)
        files = [f for f in r.stdout.strip().splitlines() if f]
        if len(files) >= 1:
            add_alert("Screenshot activity","medium","flameshot","-",
                      os.environ.get("USER","unknown"),
                      f"{len(files)} screenshot(s) taken in last 5 min",
                      "Screen contents captured — visible data at risk")
    except: pass


def scan_network():
    try:
        r = subprocess.run(["ss","-tunp"], capture_output=True, text=True, timeout=5)
        for line in r.stdout.splitlines():
            if "python" in line.lower() and "ESTAB" in line and "live_monitor" not in line:
                add_alert("Network exfiltration","high","python3","-",
                          os.environ.get("USER","unknown"),
                          "Python process has active outbound connection",
                          "Captured data may be sent to attacker")
    except: pass


def monitor_loop():
    global scan_count
    print("\n  [Monitor] Scanning every 3 seconds...\n")
    while True:
        scan_count += 1
        scan_keyboard_devices()
        scan_suspicious_processes()
        scan_main_py()
        scan_suspicious_files()
        scan_network()
        # Only check resolved status every 10th scan to give dashboard time to show kill button
        if scan_count % 10 == 0:
            with alert_lock:
                for a in alerts:
                    if a["status"] == "active" and a["pid"] not in ["-","unknown"]:
                        try: os.kill(int(a["pid"]), 0)
                        except (ProcessLookupError, ValueError, PermissionError):
                            a["status"] = "resolved"
        time.sleep(SCAN_INTERVAL)


def get_captured_data():
    LOG_DIR = HOME / "keylogger-project" / "logs"
    ks_path = LOG_DIR / "keystrokes.log"
    key_entries, reconstructed = [], []
    if ks_path.exists():
        for line in ks_path.read_text().splitlines():
            if line.startswith("[2") and "] " in line:
                parts = line.split("] ", 1)
                ts, key = parts[0][1:], parts[1]
                key_entries.append((ts, key))
                if key == "[SPACE]": reconstructed.append(" ")
                elif key == "[ENTER]": reconstructed.append("\n")
                elif key == "[BACKSPACE]":
                    if reconstructed: reconstructed.pop()
                elif not (key.startswith("[") and key.endswith("]")):
                    reconstructed.append(key)
    cb_path = LOG_DIR / "clipboard.log"
    clips = []
    if cb_path.exists():
        for block in cb_path.read_text().split("-" * 40):
            block = block.strip()
            if not block or "SESSION" in block or "===" in block: continue
            ts, content = "", ""
            for line in block.splitlines():
                if line.startswith("[2") and "CLIPBOARD:" in line:
                    ts = line.split("]")[0][1:]
                elif not line.startswith("[") and not line.startswith("="):
                    content += line + " "
            if content.strip(): clips.append((ts, content.strip()[:150]))
    ss_dir = LOG_DIR / "screenshots"
    screenshots = []
    if ss_dir.exists():
        for f in sorted(ss_dir.glob("*.png"), key=lambda f: f.stat().st_mtime, reverse=True)[:6]:
            screenshots.append((f.name, f.stat().st_size // 1024))
    return key_entries[-30:], "".join(reconstructed)[:400], clips[-5:], screenshots, len(key_entries), len(clips)


def get_dashboard_html():
    cap_keys, cap_recon, cap_clips, cap_ss, total_keys, total_clips = get_captured_data()
    total_ss = len(cap_ss)

    def esc(s):
        return s.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;")

    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    uptime = str(datetime.datetime.now() - start_time).split(".")[0]

    with alert_lock:
        alerts_json = json.dumps(list(reversed(alerts)))
        active = sum(1 for a in alerts if a["status"] == "active")
        high = sum(1 for a in alerts if a["severity"] == "high" and a["status"] == "active")
        medium = sum(1 for a in alerts if a["severity"] == "medium" and a["status"] == "active")
        total = len(alerts)

    session = os.environ.get("XDG_SESSION_TYPE", "unknown")

    # Build keystroke rows
    kr = ""
    for ts, key in cap_keys:
        kr += ('<tr><td class="log-ts">' + esc(ts) + '</td>'
               + '<td class="log-key">' + esc(key) + '</td></tr>')
    if not kr:
        kr = '<tr><td colspan="2" class="empty-row">No keystrokes captured yet</td></tr>'

    # Build clipboard
    cs = ""
    for ts, content in cap_clips:
        cs += ('<div class="clip-item">'
               + '<span class="clip-ts">' + esc(ts) + '</span>'
               + '<div class="clip-text">' + esc(content) + '</div>'
               + '</div>')
    if not cs:
        cs = '<p class="empty-row">No clipboard data yet</p>'

    # Build screenshots
    sss = ""
    for name, size in cap_ss:
        sss += ('<div class="ss-card">'
                + '<div class="ss-icon">&#128247;</div>'
                + '<div class="ss-name">' + esc(name) + '</div>'
                + '<div class="ss-size">' + str(size) + ' KB</div>'
                + '</div>')
    if not sss:
        sss = '<p class="empty-row">No screenshots yet</p>'

    recon_text = esc(cap_recon) if cap_recon else "(waiting for keystrokes...)"
    status_badge = ("THREATS DETECTED: " + str(active)) if active > 0 else "SYSTEM CLEAN"
    status_cls = "badge-danger" if active > 0 else "badge-safe"

    return ('''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Defense Monitor</title>
<style>
:root {
  --bg: #12171c;
  --panel: #1a2130;
  --card: #1e2a38;
  --border: #2a3a4a;
  --text: #e8edf2;
  --muted: #7f8fa4;
  --accent: #4a9eff;
  --danger: #ff4757;
  --warning: #ffa502;
  --success: #2ed573;
  --shadow: 0 4px 12px rgba(0,0,0,0.3);
}
*{margin:0;padding:0;box-sizing:border-box}
body{font-family:'Segoe UI',-apple-system,sans-serif;background:var(--bg);color:var(--text);font-size:14px}

.header{background:var(--panel);border-bottom:1px solid var(--border);padding:16px 28px;display:flex;justify-content:space-between;align-items:center}
.header h1{font-size:18px;font-weight:700;color:var(--text)}
.header h1 .accent{color:var(--accent)}
.header-right{display:flex;align-items:center;gap:12px}
.live{display:flex;align-items:center;gap:6px;font-size:12px;color:var(--muted)}
.dot{width:8px;height:8px;border-radius:50%;background:var(--success);animation:pulse 1.5s infinite}
@keyframes pulse{0%,100%{opacity:1}50%{opacity:0.3}}
.badge{padding:5px 14px;border-radius:20px;font-size:12px;font-weight:700;letter-spacing:0.5px}
.badge-danger{background:rgba(255,71,87,0.15);color:var(--danger);border:1px solid rgba(255,71,87,0.4)}
.badge-safe{background:rgba(46,213,115,0.15);color:var(--success);border:1px solid rgba(46,213,115,0.4)}

.stats-bar{display:grid;grid-template-columns:repeat(4,1fr);gap:1px;background:var(--border);border-bottom:1px solid var(--border)}
.stat{background:var(--panel);padding:16px 20px;text-align:center}
.stat-num{font-size:28px;font-weight:800;line-height:1}
.stat-num.red{color:var(--danger)}
.stat-num.orange{color:var(--warning)}
.stat-num.green{color:var(--success)}
.stat-num.blue{color:var(--accent)}
.stat-label{font-size:10px;color:var(--muted);text-transform:uppercase;letter-spacing:1px;margin-top:4px}

.info-bar{background:var(--panel);border-bottom:1px solid var(--border);padding:8px 28px;display:flex;gap:28px;font-size:11px;color:var(--muted)}
.info-bar span strong{color:var(--text)}

.body{padding:20px 28px}
.section-head{font-size:13px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:1px;margin-bottom:12px;margin-top:20px;display:flex;align-items:center;gap:8px}
.section-head:first-child{margin-top:0}

.grid2{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:14px}
.grid31{display:grid;grid-template-columns:2fr 1fr;gap:14px;margin-bottom:14px}
.grid4{display:grid;grid-template-columns:repeat(4,1fr);gap:14px;margin-bottom:14px}

.card{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:16px;box-shadow:var(--shadow)}
.card-title{font-size:12px;font-weight:700;color:var(--muted);text-transform:uppercase;letter-spacing:0.8px;margin-bottom:10px}

.mini-stat{text-align:center}
.mini-num{font-size:26px;font-weight:800}
.mini-num.red{color:var(--danger)}
.mini-num.orange{color:var(--warning)}
.mini-num.blue{color:var(--accent)}
.mini-num.green{color:var(--success)}
.mini-label{font-size:10px;color:var(--muted);text-transform:uppercase;letter-spacing:0.8px;margin-top:2px}

.recon-box{background:#0d1117;color:#3fb950;padding:12px;border-radius:8px;font-family:'Courier New',monospace;font-size:13px;line-height:1.7;max-height:130px;overflow-y:auto;white-space:pre-wrap;word-wrap:break-word;border:1px solid #21262d}

.clip-item{border-left:3px solid var(--accent);padding:8px 12px;margin-bottom:8px;background:rgba(74,158,255,0.07);border-radius:0 6px 6px 0}
.clip-ts{font-size:10px;color:var(--muted);font-family:monospace}
.clip-text{font-size:12px;color:var(--text);margin-top:3px;line-height:1.4}

.log-scroll{max-height:190px;overflow-y:auto}
table{width:100%;border-collapse:collapse}
table th{text-align:left;padding:6px 8px;font-size:10px;color:var(--muted);text-transform:uppercase;letter-spacing:0.5px;border-bottom:1px solid var(--border)}
table td{padding:5px 8px;border-bottom:1px solid rgba(255,255,255,0.04)}
.log-ts{color:var(--muted);font-family:monospace;font-size:11px;white-space:nowrap}
.log-key{font-family:monospace;font-weight:600;font-size:13px;color:var(--accent)}

.ss-grid{display:grid;grid-template-columns:repeat(2,1fr);gap:8px}
.ss-card{background:rgba(255,255,255,0.04);border:1px solid var(--border);border-radius:8px;padding:10px;text-align:center}
.ss-icon{font-size:22px;margin-bottom:4px}
.ss-name{font-size:9px;font-family:monospace;color:var(--muted);display:block;word-break:break-all}
.ss-size{font-size:10px;color:var(--accent);margin-top:2px;display:block}

.empty-row{color:var(--muted);font-size:12px;padding:12px 0;text-align:center}

.alert-card{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:16px;margin-bottom:10px;box-shadow:var(--shadow);position:relative;overflow:hidden}
.alert-card::before{content:'';position:absolute;left:0;top:0;bottom:0;width:4px}
.alert-card.high::before{background:var(--danger)}
.alert-card.medium::before{background:var(--warning)}
.alert-card.resolved,.alert-card.killed{opacity:0.4}
.alert-head{display:flex;justify-content:space-between;align-items:flex-start;margin-bottom:6px}
.alert-cat{font-size:14px;font-weight:700;color:var(--accent)}
.alert-time{font-size:10px;color:var(--muted);font-family:monospace;white-space:nowrap;margin-left:10px}
.alert-reason{font-size:13px;color:var(--text);margin-bottom:8px;line-height:1.4}
.alert-meta{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px}
.tag{font-size:10px;font-weight:700;padding:3px 10px;border-radius:12px;letter-spacing:0.3px}
.tag-proc{background:rgba(255,255,255,0.07);color:var(--muted)}
.tag-high{background:rgba(255,71,87,0.15);color:var(--danger)}
.tag-medium{background:rgba(255,165,2,0.15);color:var(--warning)}
.tag-active{background:rgba(46,213,115,0.15);color:var(--success)}
.tag-resolved,.tag-killed{background:rgba(255,255,255,0.07);color:var(--muted)}
.alert-risk{font-size:12px;color:var(--warning);padding:8px 12px;background:rgba(255,165,2,0.08);border-radius:6px;border-left:3px solid var(--warning);line-height:1.4}
.kill-btn{margin-top:10px;background:rgba(255,71,87,0.1);color:var(--danger);border:1.5px solid rgba(255,71,87,0.5);padding:7px 18px;border-radius:8px;font-size:12px;font-weight:700;cursor:pointer;letter-spacing:0.3px;transition:all 0.2s}
.kill-btn:hover{background:var(--danger);color:#fff}

.no-alert{background:var(--card);border:1px solid var(--border);border-radius:10px;padding:40px;text-align:center;color:var(--muted);font-size:14px}

.footer{text-align:center;padding:16px;font-size:11px;color:var(--muted);border-top:1px solid var(--border);margin-top:8px}
</style>
</head>
<body>

<div class="header">
  <h1>&#128737; <span class="accent">Defense Monitor</span> — Live Dashboard</h1>
  <div class="header-right">
    <div class="badge ''' + status_cls + '''">''' + status_badge + '''</div>
    <div class="live"><div class="dot"></div>''' + session.upper() + ''' &mdash; Auto-refresh 5s</div>
  </div>
</div>

<div class="stats-bar">
  <div class="stat"><div class="stat-num red">''' + str(high) + '''</div><div class="stat-label">High severity</div></div>
  <div class="stat"><div class="stat-num orange">''' + str(medium) + '''</div><div class="stat-label">Medium severity</div></div>
  <div class="stat"><div class="stat-num green">''' + str(total - active) + '''</div><div class="stat-label">Resolved</div></div>
  <div class="stat"><div class="stat-num blue">''' + str(scan_count) + '''</div><div class="stat-label">Scans done</div></div>
</div>

<div class="info-bar">
  <span>Uptime: <strong>''' + uptime + '''</strong></span>
  <span>Last scan: <strong>''' + now + '''</strong></span>
  <span>Interval: <strong>3s</strong></span>
  <span>Total alerts: <strong>''' + str(total) + '''</strong></span>
</div>

<div class="body">

<div class="section-head">&#128202; Captured data</div>
<div class="grid4">
  <div class="card mini-stat"><div class="mini-num red">''' + str(total_keys) + '''</div><div class="mini-label">Keystrokes</div></div>
  <div class="card mini-stat"><div class="mini-num orange">''' + str(total_clips) + '''</div><div class="mini-label">Clipboard</div></div>
  <div class="card mini-stat"><div class="mini-num blue">''' + str(total_ss) + '''</div><div class="mini-label">Screenshots</div></div>
  <div class="card mini-stat"><div class="mini-num green">''' + str(total) + '''</div><div class="mini-label">Alerts</div></div>
</div>

<div class="grid2">
  <div class="card">
    <div class="card-title">&#9000; Reconstructed input</div>
    <div class="recon-box">''' + recon_text + '''</div>
  </div>
  <div class="card">
    <div class="card-title">&#128203; Clipboard captures</div>
    <div style="max-height:130px;overflow-y:auto">''' + cs + '''</div>
  </div>
</div>

<div class="grid31">
  <div class="card">
    <div class="card-title">&#9000; Keystroke log (last 30)</div>
    <div class="log-scroll">
      <table>
        <tr><th>Timestamp</th><th>Key</th></tr>
        ''' + kr + '''
      </table>
    </div>
  </div>
  <div class="card">
    <div class="card-title">&#128247; Screenshots</div>
    <div class="ss-grid">''' + sss + '''</div>
  </div>
</div>

<div class="section-head">&#128337; Alert timeline</div>
<div id="timeline"></div>

</div>

<div class="footer">Defense Monitor &mdash; Educational PBL Cybersecurity Project</div>

<script>
var alertData = ''' + alerts_json + ''';
function renderTimeline() {
  var el = document.getElementById('timeline');
  if (!alertData.length) {
    el.innerHTML = '<div class="no-alert">No threats detected yet. Start the keylogger to see real-time detection.</div>';
    return;
  }
  var html = '';
  alertData.forEach(function(a) {
    var cls = a.severity + (a.status !== 'active' ? ' ' + a.status : '');
    html += '<div class="alert-card ' + cls + '">';
    html += '<div class="alert-head">';
    html += '<span class="alert-cat">' + a.category + '</span>';
    html += '<span class="alert-time">' + a.time + '</span>';
    html += '</div>';
    html += '<div class="alert-reason">' + a.reason + '</div>';
    html += '<div class="alert-meta">';
    html += '<span class="tag tag-proc">Process: ' + a.process + '</span>';
    html += '<span class="tag tag-proc">PID: ' + a.pid + '</span>';
    html += '<span class="tag tag-proc">User: ' + a.user + '</span>';
    html += '<span class="tag tag-' + a.severity + '">' + a.severity.toUpperCase() + '</span>';
    html += '<span class="tag tag-' + a.status + '">' + a.status.toUpperCase() + '</span>';
    html += '</div>';
    html += '<div class="alert-risk">&#9888; ' + a.risk + '</div>';
    if (a.pid !== '-' && a.pid !== 'unknown' && a.status !== 'killed') {
      html += '<button class="kill-btn" onclick="killProcess(\\'' + a.pid + '\\')">&#128683; Kill process (PID ' + a.pid + ')</button>';
    }
    html += '</div>';
  });
  el.innerHTML = html;
}
function killProcess(pid) {
  if (confirm('Terminate keylogger process PID ' + pid + '?')) {
    fetch('/kill/' + pid).then(function() { setTimeout(function(){ location.reload(); }, 500); });
  }
}
renderTimeline();
setTimeout(function() { location.reload(); }, 5000);
</script>
</body></html>''')


class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.startswith("/kill/"):
            pid = self.path.split("/kill/")[1].strip()
            try:
                result = subprocess.run(["kill", pid], capture_output=True)
                with alert_lock:
                    for a in alerts:
                        if a["pid"] == pid:
                            a["status"] = "killed"
                print(f"  [Kill] Sent SIGTERM to PID {pid}")
            except Exception as e:
                print(f"  [Kill] Error: {e}")
            self.send_response(200)
            self.send_header("Content-Type","text/plain")
            self.end_headers()
            self.wfile.write(b"OK")
            return
        self.send_response(200)
        self.send_header("Content-Type","text/html")
        self.send_header("Cache-Control","no-cache")
        self.end_headers()
        self.wfile.write(get_dashboard_html().encode())
    def log_message(self, format, *args): pass


def main():
    print("""
╔══════════════════════════════════════════════════════════════╗
║       REAL-TIME KEYLOGGER DEFENSE MONITOR                   ║
║  Dashboard: http://localhost:8888                            ║
║  Press Ctrl+C to stop.                                       ║
╚══════════════════════════════════════════════════════════════╝
""")
    threading.Thread(target=monitor_loop, daemon=True).start()
    server = HTTPServer(("localhost", WEB_PORT), DashboardHandler)
    print(f"  [Server] Dashboard at http://localhost:{WEB_PORT}\n")
    import webbrowser
    webbrowser.open(f"http://localhost:{WEB_PORT}")
    try: server.serve_forever()
    except KeyboardInterrupt:
        print("\n  [Monitor] Stopped.")
        server.shutdown()

if __name__ == "__main__":
    main()
