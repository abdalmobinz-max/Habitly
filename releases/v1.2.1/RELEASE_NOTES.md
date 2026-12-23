# Habitly Pro v1.2.1 — Visible History Matrix Ticks & Web UI Parity

## Minor Update (`v1.2.1`)
- **Web-Matched Habit Checkboxes (`HabitCheckWidget`)**: Replaced faded Fusion `QCheckBox` controls in the **Habit tracker** monthly matrix and **Due today** dashboard checklist with custom `QPainter`-rendered `22x22` rounded squares featuring crisp white `✓` checkmarks (`#255d46` forest green when active/unlocked and high-contrast `#739586` muted sage green when locked) so historical locked checkmarks remain clearly visible.
- **Matrix Table Sizing Polish**: Dynamically fits the Habit Tracker matrix table height to the configured habits instead of leaving blank vertical padding beneath rows.

## Highlights
- **Zero Duplicate Discord Cards Side-by-Side**: `HabitlyPro.exe` (`habitly_desktop/rpc_worker.py`) detects standalone `SmartRPC v2.0.0` (via mutex, process check, and proxy-bypassed `http://127.0.0.1:6465/health`) and automatically yields Discord Rich Presence + port `6465` to SmartRPC v2.0.0 while keeping Habitly Pro telemetry ingestion, Google Sign-In/cloud sync (`users/{uid}`), and habit tracking active.
- **Native Habit & Telemetry Sync**: Continues syncing `users/{uid}`, `users/{uid}/telemetry/{YYYY-MM-DD}`, and immutable `dayLocks/{YYYY-MM-DD}` cleanly alongside SmartRPC `v2.0.0`.
- **Clean Packaging (`releases/v1.2.1/`)**: Includes `Habitly-Pro-v1.2.1-Setup.exe` (pure native PySide6 desktop installer) and `habitly-pro-v1.2.1-source.zip` (self-hostable GitHub Pages + Firebase source bundle).

## Upgrade Notes
- Install **`Habitly-Pro-v1.2.1-Setup.exe`** to upgrade existing installs in-place under `%LocalAppData%\Programs\HabitlyPro\`.
- Run alongside **`SmartRPC-v2.0.0-Setup.exe`** from [`abdalmobinz-max/Smart-RPC`](https://github.com/abdalmobinz-max/Smart-RPC/releases) for full browser favicon + video thumbnail Discord Rich Presence with zero card duplication.
