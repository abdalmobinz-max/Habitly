<div align="center">

# Habitly Pro — Habit & Telemetry Ecosystem (`v1.0.0`)

**Calm Multi-Scale Habit Tracker, Cloud-Locked Daily Accountability & SmartRPC Desktop Telemetry for Web and Windows 10 & 11**

![Platform](https://img.shields.io/badge/Platform-Web%20%2B%20Windows%2010%20%2F%2011-173e2f?style=for-the-badge&logo=windows)
![Release](https://img.shields.io/badge/Release-v1.0.0-255d46?style=for-the-badge)
![Desktop](https://img.shields.io/badge/Desktop-PySide6%20(Qt6)-41CD52?style=for-the-badge&logo=qt&logoColor=white)
![Backend](https://img.shields.io/badge/Backend-Firebase%20Auth%20%2B%20Firestore-FFCA28?style=for-the-badge&logo=firebase&logoColor=black)
![License](https://img.shields.io/badge/License-MIT-173e2f?style=for-the-badge)

A synchronized **GitHub Pages web application** and **100% native Windows desktop application** backed by Firebase Authentication and Cloud Firestore, paired with [**SmartRPC (`v1.2.0`)**](./RPC%20Assets/README.md) — logging desktop focus, gaming, and media durations privately even when Discord Rich Presence is turned off.

</div>

---

## Key Features

- **Multi-Scale Dashboard**:
  - Daily, weekly, and monthly completion donuts (`Today`, `This week`, `This month`), 4 KPI stat cards (`Completed`, `Due today`, `Best streak`, `This week`), monthly bar chart, animated Aquarium widget, top habits breakdown, and interactive day-by-day drill-down.
  - **Live Desktop & Gaming Telemetry Card**: Streams cumulative whole-day `Gaming mins`, `Focus mins`, `Other / Media`, and top active apps from SmartRPC (`users/{uid}/telemetry/{YYYY-MM-DD}`) without resetting across sync flushes.
- **Usage & Screen-Time History Tab** *(right under Dashboard)*:
  - Inspect any day's screen time via date controls and quick recent-day pills, 5 summary KPIs, and a 14-day stacked screen-time trend bar chart.
  - **Clickable Pie / Donut Chart (`Categories` & `Top Apps`)**: Click any slice (`Focus & Work`, `Gaming`, `Other & Media`, or individual apps) to view that section's per-app usage bars and timestamped session activity logs.
- **Descriptive Habit Tracker**:
  - Monthly calendar matrix with weekend, today, and locked-day column indicators alongside live completion percentages.
  - **4 Summary Analytics Cards** (`Monthly consistency`, `Strongest habit`, `Needs attention`, `Perfect days`) plus a clickable **Per-Habit Deep-Dive Panel** showing active streak, best month streak, weekday vs. weekend completion rates, auto-rule badge, and a 31-day heat strip.
- **Cloud-Enforced Day Locking (`Lock the day` + Auto-Lock)**:
  - Click **`🔒 Lock the day`** in **Due today** to freeze today's habits and remaining count — all checkboxes and SmartRPC auto-rules become uneditable, and both the Dashboard banner and Aquarium display *"You are done for the day with X fishes left in aquarium."* until tomorrow refreshes automatically.
  - Any past day older than **1 extra day** (`age > 1 day`) automatically locks permanently so historical streaks cannot be edited retroactively.
  - Enforced server-side via immutable `users/{userId}/dayLocks/{date}` documents and append-only `lockedDays` rules in [`firestore.rules`](./firestore.rules).
- **Auto-Habit Threshold Rules & Two-Way SmartRPC Sync**:
  - Attach optional rules per habit in Settings (`Focus ≥ Xm` or `Gaming ≤ Xm`) to auto-complete or uncheck today's unlocked habits from live telemetry.
  - Toggle **Sync with Smart-RPC** (`users/{uid}.settings.rpcSyncEnabled`) from Web, Desktop, or SmartRPC — changes mirror across all connected clients.
- **Pure Native Windows Desktop App (`Habitly-Pro-v1.0.0-Setup.exe`)**:
  - Built from scratch in **PySide6 (Qt6)** (`<1s` offline cache startup, Google OAuth / Email / UID linking, System Tray quick-toggles, built-in SmartRPC daemon) — zero browser tabs or localhost webview wrappers.

---

## Download & Setup (`releases/v1.0.0/`)

### Option 1: Windows Stock Desktop Installer (`Habitly-Pro-v1.0.0-Setup.exe`)
1. Download and run **[`releases/v1.0.0/Habitly-Pro-v1.0.0-Setup.exe`](./releases/v1.0.0/Habitly-Pro-v1.0.0-Setup.exe)**.
2. Installs cleanly into `%LocalAppData%\Programs\HabitlyPro\HabitlyPro.exe` with Start Menu / Desktop shortcuts and standard Windows Uninstall support.
3. Launch **Habitly Pro** and sign in with **Google**, **Email / Password**, or link your Firebase UID + external **`habitly-service-account.json`** in **Settings**.
4. *(Companion app)* Install **[`RPC Assets/release/v1.2.0/SmartRPC-v1.2.0-Setup.exe`](./RPC%20Assets/release/v1.2.0/SmartRPC-v1.2.0-Setup.exe)** if you also run standalone SmartRPC — closing either app keeps System Tray telemetry running until **Quit**.

### Option 2: Live Web App (GitHub Pages Root `/`) & Self-Host Archive
1. Root `index.html`, `src/`, `styles/`, and `assets/` use relative `./` paths for direct **GitHub Pages** deployment (`main` branch, `/ (root)`).
2. Or extract **[`releases/v1.0.0/habitly-pro-v1.0.0-source.zip`](./releases/v1.0.0/habitly-pro-v1.0.0-source.zip)** and follow **`SETUP.md`** inside the archive:
   - Paste your Firebase Web Config into `src/config/firebase.js` (see [`firebase.config.example.js`](./firebase.config.example.js)).
   - Add your GitHub Pages domain to **Firebase Console → Authentication → Settings → Authorized domains**.

### Option 3: Build All Releases From Source
```powershell
# 1. Build Web Self-Host Release Zip (Node.js 18+, zero npm dependencies)
node scripts/build-release.mjs

# 2. Build Pure Native Desktop EXE + Windows Setup Installer (PySide6 + PyInstaller + Inno Setup 6)
.\build_exe.ps1

# 3. Build Companion SmartRPC v1.2.0 EXE, Source Zip & Installer
powershell -ExecutionPolicy Bypass -File "RPC Assets\build.ps1"
```

---

## Cloud Data Schema & Security Rules

All data syncs directly through **Firebase Authentication + Cloud Firestore** (`habitly-5c746` by default in `src/config/firebase.js`):

| Firestore Path | Purpose | Protection |
| :--- | :--- | :--- |
| `users/{userId}` | Profile, `habits`, `habitConfigs`, monthly `data`, `lockedDays`, `settings.rpcSyncEnabled` | Owner-only read/create/update; `lockedDays` is append-only; delete disabled |
| `users/{userId}/telemetry/{YYYY-MM-DD}` | Cumulative `focusMinutes`, `gamingMinutes`, `otherMinutes`, `apps`, `appCategories`, timestamped `logs` | Owner-only read/write with field & size validation |
| `users/{userId}/dayLocks/{YYYY-MM-DD}` | Immutable snapshot created when clicking **Lock the day** or auto-locking after 1 extra day | Owner-only read/create; **`update` and `delete` permanently denied (`if false`)** |

> [!IMPORTANT]
> Publish the full contents of [`firestore.rules`](./firestore.rules) under **Firebase Console → Firestore Database → Rules** before deploying updates to enable cloud-side immutable `dayLocks` enforcement.

---

## External Config Hygiene (Desktop & SmartRPC)

Runtime secrets are **never bundled** into executables or release `.zip` packages. Place custom configs beside the installed `.exe` or in `%APPDATA%\HabitlyPro\` / `%APPDATA%\SmartRPC\`:
- `rpc_config.json` (auto-created on first run; see [`RPC Assets/rpc_config.example.json`](./RPC%20Assets/rpc_config.example.json))
- `habitly-service-account.json` (optional Firebase Admin SDK / REST key; see [`RPC Assets/habitly-service-account.example.json`](./RPC%20Assets/habitly-service-account.example.json))

---

## Project Structure

```text
├── index.html                        # Root web app entry point (GitHub Pages compatible)
├── src/
│   ├── config/firebase.js            # Firebase 12.8.0 ESM configuration
│   ├── state/store.js                # State normalization, stats, Day Lock & 1-day auto-lock logic
│   ├── services/
│   │   ├── storage.js                # Cloud Firestore sync, telemetry listeners & dayLocks merge
│   │   └── telemetryRules.js         # SmartRPC auto-habit evaluator (skips locked days)
│   └── ui/                           # Modular auth, dashboard, history, tracker & settings views
├── styles/                           # Modular CSS (variables, layout, components, auth)
├── habitly_desktop/
│   ├── store.py                      # Shared native state, stats & Day Lock enforcement
│   ├── firebase_service.py           # Firebase Auth REST + OAuth PKCE + Firestore + dayLocks sync
│   ├── rpc_worker.py                 # Integrated SmartRPC background worker thread
│   ├── theme.py                      # Habitly QSS + QPainter donuts, pie chart, heat strip & aquarium
│   ├── tray.py                       # Native Windows QSystemTrayIcon with independent toggles
│   ├── main_window.py                # Main PySide6 desktop shell + autosave + midnight rollover
│   └── views/                        # Native Dashboard, History, Descriptive Tracker & Settings
├── desktop_app.py                    # Pure native PySide6 desktop entry point
├── assets/                           # Bespoke Habitly Pro forest-green icon (.ico & .png)
├── installer/HabitlyPro.iss          # Inno Setup 6 Windows installer script (v1.0.0)
├── scripts/
│   ├── build-release.mjs             # Zero-dependency releases/v1.0.0/habitly-pro-v1.0.0-source.zip builder
│   └── generate_icon.py              # Multi-resolution icon generator
├── HabitlyPro.spec                   # PyInstaller spec -> dist/Habitly-Pro-v1.0.0.exe
├── build_exe.ps1                     # Compiles EXE + Habitly-Pro-v1.0.0-Setup.exe & cleans build/dist
├── releases/v1.0.0/                  # Habitly-Pro-v1.0.0-Setup.exe & habitly-pro-v1.0.0-source.zip
├── RPC Assets/                       # Nested SmartRPC v1.2.0 repository & habitly_bridge.py
├── firestore.rules                   # Hardened Firestore Security Rules (including dayLocks)
└── LICENSE                           # MIT License
```

## License
Released under the [MIT License](./LICENSE).
