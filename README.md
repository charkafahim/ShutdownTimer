# Shutdown Timer

A lightweight Windows desktop utility for scheduling an automatic PC shutdown. It features a countdown timer, quick presets, pause/resume and cancel controls, a system-tray interface, and a test mode that never shuts down the computer.

## Features

- Schedule shutdowns in seconds, minutes, or hours.
- Quick presets for 15 minutes, 30 minutes, 1 hour, and 2 hours.
- Live countdown with pause, resume, and cancel controls.
- Confirmation before starting a timer.
- A warning during the final 60 seconds.
- System-tray support with Open and Exit actions.
- Prevents Windows from automatically sleeping while a countdown is active.
- Skips shutdown if the deadline was missed by more than 60 seconds (for example, after the PC sleeps through the deadline).
- Single-instance behavior: opening the app again brings the existing window forward.
- Rotating application log at `%LOCALAPPDATA%\ShutdownTimer\app.log`.
- `--dry-run` mode for safe testing.

## Screenshots

### Main Interface

![Shutdown Timer main interface](assets/screenshots/Interface.png)

### Active Countdown Prompt

![Shutdown Timer active countdown confirmation](assets/screenshots/Prompt.png)

### Invalid Value Caution

![Shutdown Timer Invalid Value Caution](assets/screenshots/Limit.png)

## Safety notes

**Save your work before scheduling a shutdown.** When the countdown expires, the app asks Windows to shut down using:

```text
shutdown.exe /s /t 0
```

It does not use `/f` to force-close applications. Applications with unsaved work may delay or block shutdown.

Before the app sends a shutdown request, cancelling simply stops its own countdown. If the app has already sent its shutdown request, it can attempt to abort that request.

The app does not save an active timer between launches. Exiting the app cancels an active countdown after confirmation.

## Requirements

- Windows
- Python 3.11 or newer for running from source or building the application
- Internet access for the first dependency installation/build

The packaged executable can run on a Windows PC without a separate Python installation.

## Run from source

Open a terminal in the project directory and run:

```powershell
py -m pip install -r requirements.txt
py main.py --dry-run
```

Use normal mode only when you are ready to schedule a real shutdown:

```powershell
py main.py
```

`--dry-run` is the safe test mode. It does not execute the Windows shutdown command.

## Build the Windows executable

The simplest method is to double-click `build.bat`.

The script:
1. Creates a local virtual environment in `.venv` if one does not exist.
2. Installs development dependencies.
3. Runs the test suite.
4. Builds a single-file, windowed executable with PyInstaller.

The output is:

```text
dist\ShutdownTimer.exe
```

To perform the steps manually:

```powershell
py -m venv .venv
.venv\Scripts\activate
py -m pip install -r requirements-dev.txt
py -m pytest -q
py -m PyInstaller --noconfirm --clean ShutdownTimer.spec
```

**Windows SmartScreen Warning**

When launching ShutdownTimer for the first time, Windows may show a Microsoft Defender SmartScreen warning because the application is not digitally signed.

If you downloaded the executable from the official [GitHub Releases](https://github.com/charkafahim/ShutdownTimer/releases) page:

1. Click **More info**.
2. Click **Run anyway** to launch the application.

Only proceed if you downloaded the executable from the official repository.

## Run the tests

Install the development dependencies:

```powershell
py -m pip install -r requirements-dev.txt
```

Then run:

```powershell
py -m pytest -q
```

The tests cover duration validation, countdown timing, pause/resume, cancellation, shutdown-command outcomes, missed deadlines, dry-run behavior, and GUI smoke tests when PySide6 is available.

The tests use fake clocks and mocked Windows commands; they are designed not to shut down the test computer.

## GitHub Actions

A workflow is included at `.github/workflows/build.yml`.

It runs on pushes and manual dispatches. It installs Python dependencies, runs the tests, builds the Windows executable, and uploads `ShutdownTimer.exe` as a workflow artifact.

For a user-facing download, publish the executable as an asset attached to a GitHub Release. Do not commit generated build folders or the local virtual environment.

## Project structure

```text
ShutdownTimer/
├── .github/
│   └── workflows/
│       └── build.yml
├── assets/
│   └── icon.ico
├── tests/
│   ├── conftest.py
│   ├── test_logic.py
│   └── test_ui.py
├── build.bat
├── controller.py
├── dialogs.py
├── duration.py
├── instance.py
├── main.py
├── requirements-dev.txt
├── requirements.txt
├── shutdown.py
├── ShutdownTimer.spec
├── system.py
├── theme.py
├── timer.py
├── tray.py
└── ui.py
```

## License

This project is licensed under the MIT License.
See the [LICENSE](LICENSE) file for details.
