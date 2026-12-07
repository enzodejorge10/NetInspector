# NetInspector

NetInspector is a local-first network diagnostics and monitoring application for administrators, students and defensive security work. It reads operating-system interface data, runs bounded ping and DNS checks, inspects the default route, graphs real interface counters, stores optional local history, and exports reports. It does not configure network devices or send telemetry.

## Features

- Dark Qt desktop UI with dashboard, interfaces, connectivity, DNS, gateway, live traffic monitor, diagnostics, reports and settings.
- Interface data from psutil; actual ping utility with fixed argument lists and timeouts; DNS through dnspython.
- Local SQLite preferences and check history; JSON, CSV and HTML reports with IP/MAC anonymization.
- CLI for interfaces, ping, DNS, gateway and diagnostics.
- Linux and Windows build workflows. Windows binaries must be built and smoke-tested on Windows.

## Screenshots

These are captures of the running GUI. Live network values vary by machine and are not filled with sample data.

![Connectivity tests](docs/screenshots/connectivity.png)

![DNS analyzer](docs/screenshots/dns-analyzer.png)

![Reports](docs/screenshots/reports.png)

![Settings](docs/screenshots/settings.png)

## Requirements

Python 3.10+ (Python 3.12 recommended), Linux or Windows 10/11 x64. Linux ping requires the system `ping` utility. GUI uses PySide6; installation uses an isolated virtual environment.

## Linux

```bash
./setup.sh
./run.sh
./run-cli.sh --interfaces
```

Build a native Linux executable with `./build_linux.sh`. PyInstaller bundles the current platform only; build each target on its native OS. No administrator privileges are required for normal use.

## Windows

Install Python 3.12 x64, then run `build_windows.bat` from a Developer Command Prompt. It runs tests and builds `dist/NetInspector.exe`, an onedir portable folder, and `NetInspector-Portable.zip`. Open `installer.iss` with Inno Setup to create `dist/NetInspector-Setup.exe`. To build without local Windows, push to GitHub and download the Windows artifact from Actions. The CI artifact is not a release and does not publish automatically.

Run from source with `py -3.12 -m venv .venv`, `.venv\\Scripts\\activate`, `pip install -e .`, then `netinspector-gui` or `netinspector --interfaces`.

On Ubuntu, `./build_windows_wine.sh` can attempt a Windows bundle using Wine and downloads a Windows Python runtime plus dependencies. This route depends on Internet access and Wine, and the resulting executable still needs a native Windows smoke test before distribution. Prefer `build_windows.bat` or the Windows Actions artifact when native validation is required.

## CLI

```bash
netinspector --interfaces
netinspector --ping 1.1.1.1 --count 4
netinspector --dns example.com --type A
netinspector --dns 1.1.1.1 --type PTR
netinspector --gateway
netinspector --diagnostics
netinspector --diagnostics --report report.json
```

CLI output is JSON for easy automation. Non-success checks return exit code 2; validation and execution errors also return 2.

## Privacy and limitations

All checks run locally. Diagnostics use public resolver target `example.com` and ICMP target `1.1.1.1`, which can be blocked by networks; a failed check is only an indication. Gateway reachability currently probes TCP port 53 and may fail even when the router is reachable. The system DNS resolver list is not reliably exposed cross-platform, so dashboard resolver info is limited to the local resolver lookup and may not list configured upstream servers. Live monitoring uses actual OS counters. No report is sent anywhere.

## Development

```bash
pip install -e '.[dev]'
pytest -q
```

See [SECURITY.md](SECURITY.md), [CONTRIBUTING.md](CONTRIBUTING.md), and [CHANGELOG.md](CHANGELOG.md). License: MIT.
