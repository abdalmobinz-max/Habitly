# Habitly Pro v1.2.0 — Side-by-Side SmartRPC v2.0.0 Coordination

## Highlights
- **Zero Duplicate Discord Cards Side-by-Side**: `HabitlyPro.exe` (`habitly_desktop/rpc_worker.py`) now detects standalone `SmartRPC v2.0.0` (via mutex, process check, and proxy-bypassed `http://127.0.0.1:6465/health`) and automatically yields Discord Rich Presence + port `6465` to SmartRPC v2.0.0 while keeping Habitly Pro telemetry ingestion, Google Sign-In/cloud sync (`users/{uid}`), and habit tracking active.
- **Native Habit & Telemetry Sync**: Continues syncing `users/{uid}`, `users/{uid}/telemetry/{YYYY-MM-DD}`, and immutable `dayLocks/{YYYY-MM-DD}` cleanly alongside SmartRPC `v2.0.0`.
- **Clean Packaging (`releases/v1.2.0/`)**: Includes `Habitly-Pro-v1.2.0-Setup.exe` (pure native PySide6 desktop installer) and `habitly-pro-v1.2.0-source.zip` (self-hostable GitHub Pages + Firebase source bundle).

## Upgrade Notes
- Install **`Habitly-Pro-v1.2.0-Setup.exe`** to upgrade existing installs in-place under `%LocalAppData%\Programs\HabitlyPro\`.
- Run alongside **`SmartRPC-v2.0.0-Setup.exe`** from [`abdalmobinz-max/Smart-RPC`](https://github.com/abdalmobinz-max/Smart-RPC/releases) for full browser favicon + video thumbnail Discord Rich Presence with zero card duplication.
