<div align="center">

# Habitly Pro — Habit & Telemetry Ecosystem (`v1.2.0`)

**Calm Multi-Scale Habit Tracker, Cloud-Locked Daily Accountability & Companion [SmartRPC](https://github.com/abdalmobinz-max/Smart-RPC) Desktop Telemetry**

[![Live App](https://img.shields.io/badge/Live%20Web%20App-GitHub%20Pages-173e2f?style=for-the-badge&logo=githubpages)](https://abdalmobinz-max.github.io/Habitly/)
![Platform](https://img.shields.io/badge/Platform-Web%20%2B%20Windows%2010%20%2F%2011-255d46?style=for-the-badge&logo=windows)
![Release](https://img.shields.io/badge/Release-v1.2.0-255d46?style=for-the-badge)
![Desktop](https://img.shields.io/badge/Desktop-PySide6%20(Qt6)-41CD52?style=for-the-badge&logo=qt&logoColor=white)
![Backend](https://img.shields.io/badge/Backend-Firebase%20Auth%20%2B%20Firestore-FFCA28?style=for-the-badge&logo=firebase&logoColor=black)
![License](https://img.shields.io/badge/License-MIT-173e2f?style=for-the-badge)

A synchronized **GitHub Pages web application** and **100% native Windows desktop application** backed by Firebase Authentication and Cloud Firestore, paired with its companion desktop daemon [**SmartRPC (`v2.0.0`)**](https://github.com/abdalmobinz-max/Smart-RPC) — sharing **one-click Google Sign-In** so both apps connect automatically without manual UID copying or developer JSON setup, and running side-by-side with zero duplicate Discord cards.

</div>

---

## Key Features

- **Multi-Scale Dashboard**:
  - Daily, weekly, and monthly completion donuts (`Today`, `This week`, `This month`), 4 KPI stat cards (`Completed`, `Due today`, `Best streak`, `This week`), monthly bar chart, animated Aquarium widget, top habits breakdown, and interactive day-by-day drill-down.
  - **Live Desktop & Gaming Telemetry Card**: Streams cumulative whole-day `Gaming mins`, `Focus mins`, `Other / Media`, and top active apps from SmartRPC (`users/{uid}/telemetry/{YYYY-MM-DD}`) with full-day persistence across sync flushes.
- **Usage & Screen-Time History Tab** *(right under Dashboard)*:
  - Inspect any day's screen time via date controls and quick recent-day pills, 5 summary KPIs, and a 14-day stacked screen-time trend bar chart.
  - **Clickable Pie / Donut Chart (`Categories` & `Top Apps`)**: Click any slice (`Focus & Work`, `Gaming`, `Other & Media`, or individual apps) to inspect per-app usage bars and timestamped session activity logs.
- **Descriptive Habit Tracker**:
  - Monthly calendar matrix with weekend, today, and locked-day column indicators alongside live completion percentages.
  - **4 Summary Analytics Cards** (`Monthly consistency`, `Strongest habit`, `Needs attention`, `Perfect days`) plus a clickable **Per-Habit Deep-Dive Panel** showing active streak, best month streak, weekday vs. weekend completion rates, auto-rule badge, and a 31-day heat strip.
- **Cloud-Enforced Day Locking (`Lock the day` + Auto-Lock)**:
  - Click **`🔒 Lock the day`** in **Due today** to freeze today's habits and remaining count — all checkboxes and SmartRPC auto-rules become uneditable, and both the Dashboard banner and Aquarium display *"You are done for the day with X fishes left in aquarium."* until tomorrow refreshes automatically.
  - Any past day older than **1 extra day** (`age > 1 day`) automatically locks permanently so historical stats cannot be altered retroactively.
  - Enforced server-side via immutable `users/{userId}/dayLocks/{date}` documents and append-only `lockedDays` rules in [`firestore.rules`](./firestore.rules).
- **Auto-Habit Threshold Rules & Two-Way SmartRPC Sync**:
  - Attach optional rules per habit in Settings (`Focus ≥ Xm` or `Gaming ≤ Xm`) to auto-complete or uncheck today's unlocked habits from live telemetry.
  - Toggle **Sync with Smart-RPC** (`users/{uid}.settings.rpcSyncEnabled`) from Web, Desktop, or [SmartRPC](https://github.com/abdalmobinz-max/Smart-RPC) — changes stay mirrored across all clients.
- **Pure Native Windows Desktop App (`Habitly-Pro-v1.2.0-Setup.exe`)**:
  - Built in **PySide6 (Qt6)** (`<1s` offline cache startup, common Ecosystem Google Sign-In shared with SmartRPC, System Tray quick-toggles, integrated telemetry daemon, and automatic Discord IPC yielding whenever standalone SmartRPC is active) — zero browser tabs or localhost webview wrappers.

---

## Download & Setup

### Option 1: Live Web App (GitHub Pages)
Use Habitly Pro directly in any browser at **[`abdalmobinz-max.github.io/Habitly/`](https://abdalmobinz-max.github.io/Habitly/)**.

### Option 2: Windows Stock Desktop Installer ([`Releases v1.2.0`](https://github.com/abdalmobinz-max/Habitly/releases))
1. Download and run **`Habitly-Pro-v1.2.0-Setup.exe`** from the [Releases page](https://github.com/abdalmobinz-max/Habitly/releases).
2. Installs cleanly into `%LocalAppData%\Programs\HabitlyPro\HabitlyPro.exe` with Start Menu / Desktop shortcuts, optional Windows auto-start, and standard Add/Remove Programs uninstall support.
3. Sign in once with **Google** — the shared `%APPDATA%\HabitlyEcosystem\session.json` session links **Habitly Web, Habitly Desktop, and SmartRPC automatically** with zero manual UID entry.
4. *(Companion app)* Grab **`SmartRPC-v2.0.0-Setup.exe`** from [**`abdalmobinz-max/Smart-RPC`**](https://github.com/abdalmobinz-max/Smart-RPC/releases) for standalone Discord Rich Presence (browser favicon + video thumbnail bridge) + background telemetry. Habitly Pro automatically yields Discord IPC when SmartRPC is running side-by-side.

### Option 3: Self-Host or Build From Source
1. **Self-Host on GitHub Pages**: Download **`habitly-pro-v1.2.0-source.zip`** from [`releases/v1.2.0/`](./releases/v1.2.0/habitly-pro-v1.2.0-source.zip) (or the [Releases page](https://github.com/abdalmobinz-max/Habitly/releases)) and follow `SETUP.md`:
   - Paste your Firebase Web Config into `src/config/firebase.js` (see [`firebase.config.example.js`](./firebase.config.example.js)).
   - Add your GitHub Pages domain to **Firebase Console → Authentication → Settings → Authorized domains**.
2. **Rebuild Web Source Package** (`Node.js 18+`, zero dependencies):
   ```powershell
   node scripts/build-release.mjs
   ```
3. **Rebuild Windows Installer** *(requires cloning companion [`Smart-RPC`](https://github.com/abdalmobinz-max/Smart-RPC) into `./RPC Assets/` + PyInstaller + Inno Setup 6)*:
   ```powershell
   .\build_exe.ps1
   ```

---

## Cloud Data Schema & Security Rules

All data syncs directly through **Firebase Authentication + Cloud Firestore**:

| Firestore Path | Purpose | Protection |
| :--- | :--- | :--- |
| `users/{userId}` | Profile, `habits`, `habitConfigs`, monthly `data`, `lockedDays`, `settings.rpcSyncEnabled` | Owner-only read/create/update; `lockedDays` is append-only; delete disabled |
| `users/{userId}/telemetry/{YYYY-MM-DD}` | Cumulative `focusMinutes`, `gamingMinutes`, `otherMinutes`, `apps`, `appCategories`, timestamped `logs` | Owner-only read/write with field & size validation |
| `users/{userId}/dayLocks/{YYYY-MM-DD}` | Immutable snapshot created when clicking **Lock the day** or auto-locking after 1 extra day | Owner-only read/create; **`update` and `delete` permanently denied (`if false`)** |

> [!IMPORTANT]
> Publish the full contents of [`firestore.rules`](./firestore.rules) under **Firebase Console → Firestore Database → Rules** to enforce immutable `dayLocks` and append-only `lockedDays` server-side.

---

## External Config Hygiene (Desktop)

Runtime secrets are **never bundled** into executables or release `.zip` archives. Place custom configs beside the installed `.exe` or in `%APPDATA%\HabitlyPro\`:
- `rpc_config.json` (auto-created on first run)
- `habitly-service-account.json` (optional Firebase Admin SDK / REST key)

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
│   ├── rpc_worker.py                 # Integrated SmartRPC worker (auto-yields Discord IPC if SmartRPC v2.0.0 is active)
│   ├── theme.py                      # Habitly QSS + QPainter donuts, pie chart, heat strip & aquarium
│   ├── tray.py                       # Native Windows QSystemTrayIcon with independent toggles
│   ├── main_window.py                # Main PySide6 desktop shell + autosave + midnight rollover
│   └── views/                        # Native Dashboard, History, Descriptive Tracker & Settings
├── desktop_app.py                    # Pure native PySide6 desktop entry point
├── assets/                           # Bespoke Habitly Pro forest-green icon (.ico & .png)
├── installer/HabitlyPro.iss          # Inno Setup 6 Windows installer script (v1.2.0)
├── scripts/
│   ├── build-release.mjs             # Zero-dependency release zip builder
│   └── generate_icon.py              # Multi-resolution icon generator
├── HabitlyPro.spec                   # PyInstaller spec -> dist/Habitly-Pro-v1.2.0.exe
├── build_exe.ps1                     # Compiles EXE + Habitly-Pro-v1.2.0-Setup.exe & cleans build/dist
├── releases/v1.2.0/                  # Self-hostable source archive (habitly-pro-v1.2.0-source.zip)
├── firebase.config.example.js        # Blank Firebase Web Config template
├── firestore.rules                   # Hardened Firestore Security Rules (including dayLocks)
└── LICENSE                           # MIT License
```

## License
Released under the [MIT License](./LICENSE).
