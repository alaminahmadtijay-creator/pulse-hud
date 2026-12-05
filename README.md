# // PULSE HUD v3.0 — Real-Time System Telemetry Daemon & Tactical Command HUD

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.x-000000?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-00f0ff.svg)](LICENSE)

A lightweight, zero-bloat hardware telemetry daemon and browser command console. **PULSE HUD** opens with an animated boot splash screen, then streams live CPU load, core thermals, memory and swap allocation, disk I/O, network interfaces and sockets, SQLite historical trends, and active processes over 1Hz Server-Sent Events (SSE).

> **Demo Preview:** Record a short screen capture of the boot splash fading into the live dashboard and save it as `assets/demo.gif`, then uncomment the line below:
> `<!-- ![PULSE HUD Demo](assets/demo.gif) -->`

---

## Key Features

* **Tactical Boot Splash & Themes:** Animated welcome screen on load (replayable via `intro` in the CLI bar) and instant `CYAN`, `AMBER`, or `MATRIX` color profiles.
* **1Hz Live Telemetry + SQLite History:** Streams real-time hardware metrics via SSE while persisting rolling samples in `pulse_hud.db` for `LIVE`, `15m`, or `1h` chart inspection.
* **Active Process Control (`SIGTERM`):** Inspects top CPU/RAM processes and terminates runaway tasks directly from the UI or CLI bar (with safeguards for PID 1 and the daemon itself).
* **Threshold Alerts & Webhooks:** Triggers visual alert logs and optional JSON webhook notifications when CPU load, CPU temperature, or memory usage crosses configured thresholds.
* **Built-In CLI Command Bar:** Run `help`, `window`, `theme`, `pause`, `resume`, `kill <pid>`, `export`, `clear`, or `intro` without leaving the HUD.

---

## Architecture

The diagram below shows how OS hardware metrics flow through the Python collector, persistence layer, and alert engine to the browser HUD and external API clients:

```mermaid
flowchart LR
    A["OS Kernel /proc, /sys & psutil"] --> B["SystemTelemetry (telemetry.py)"]
    B --> C["Flask Daemon (app.py)"]
    C --> D["TelemetryStore (pulse_hud.db)"]
    C --> E["AlertEngine (alerts.py)"]
    C -->|"GET /api/stats"| F["REST Clients / Postman"]
    C -->|"SSE /api/stream (1Hz)"| G["Tactical Browser HUD"]
```

---

## Repository Structure

```text
pulse-hud/
├── app.py
├── telemetry.py
├── telemetry_db.py
├── alerts.py
├── requirements.txt
├── .gitignore
├── LICENSE
├── README.md
└── templates/
    └── index.html
```

---

## Quick Start

```bash
git clone [https://github.com/alaminahmadtijay-creator/pulse-hud.git](https://github.com/alaminahmadtijay-creator/pulse-hud.git)
cd pulse-hud
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python3 app.py
```

Open **`http://127.0.0.1:5050`** in your browser.

---

## Configuration (Environment Variables)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `PULSE_WEBHOOK_URL` | `""` | Optional webhook URL for threshold alert payloads |
| `PULSE_CPU_ALERT` | `85` | CPU percentage threshold that triggers a `HIGH_CPU` alert |
| `PULSE_TEMP_ALERT` | `80` | CPU temperature (`°C`) threshold that triggers a `HIGH_TEMP` alert |
| `PULSE_MEM_ALERT` | `88` | Memory percentage threshold that triggers a `HIGH_MEM` alert |

Example with custom thresholds:

```bash
PULSE_CPU_ALERT=90 PULSE_TEMP_ALERT=85 python3 app.py
```

---

## API & CLI Reference

### HTTP Endpoints

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/` | `GET` | Serves the PULSE HUD web interface |
| `/api/stats` | `GET` | Returns a single JSON snapshot and any triggered alerts |
| `/api/history?minutes=15` | `GET` | Queries stored SQLite telemetry samples (`1` to `1440` minutes) |
| `/api/stream` | `GET` | Streams `1Hz` Server-Sent Events (`text/event-stream`) |
| `/api/kill/<pid>` | `POST` | Sends `SIGTERM` to a non-protected target process ID |

### Bottom CLI Commands

* `help` — Lists available console commands
* `window [live|15m|60m]` — Switches chart data source between live stream and SQLite history
* `theme [cyan|amber|matrix]` — Changes the HUD accent palette
* `pause` / `resume` — Pauses or resumes live UI updates
* `kill <pid>` — Sends `SIGTERM` to `<pid>`
* `export` — Downloads a JSON diagnostic snapshot
* `clear` — Clears the alert and command log
* `intro` — Replays the welcome splash screen

---

## License

Released under the **MIT License**. See [LICENSE](LICENSE) for details.