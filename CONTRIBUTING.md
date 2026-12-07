# Contributing

Use focused changes and preserve the separation between core network logic, UI, storage and utilities. Never add telemetry or automatic network configuration. Validate input, use bounded operations, and mock external network calls in tests.

1. Create a topic branch.
2. Install with `pip install -e '.[dev]'`.
3. Run `pytest -q` and manually launch the GUI for UI changes.
4. Describe tested operating systems and any platform limitations in the pull request.

Do not commit generated binaries, local databases, secrets or user network reports. New dependencies need a clear need and compatible license.
