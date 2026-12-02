# Eddy Deck

**Control your Windows PC from your Android phone: launch apps, arrange windows, control music and run routines with one tap.**

Windows and Android run the program on their own, with no AI and no subscriptions. USB and Wi-Fi work without any account. To reach your PC over mobile data, this version relies on Tailscale, which needs its app and an account on both devices.

Current version: **2.2.11 · Beta 13** · [Downloads](https://github.com/eddyorlandotp/eddy-deck/releases) · MIT License

> The app interface and the rest of the documentation are in Spanish. Translations are welcome; see [how to contribute](https://github.com/eddyorlandotp/eddy-deck/blob/main/CONTRIBUTING.md).

<p align="center">
  <img src="img/inicio.png" width="190" alt="Home: shortcuts to your apps">
  <img src="img/biblioteca.png" width="190" alt="Library: apps detected on the PC">
  <img src="img/rutinas.png" width="190" alt="Routines: several steps with one tap">
  <img src="img/musica.png" width="190" alt="Music: player and volume control">
</p>
<p align="center"><sub>Screenshots of the interface with sample data.</sub></p>

## What you can do

- **Launch apps from your phone.** It detects the Start menu, shortcuts, and Steam and Epic games. You can also add a portable `.exe`.
- **Arrange windows.** Choose the monitor and size each app opens with: left, right, vertical, maximized or half screen.
- **Build routines.** Up to 24 steps in the order you choose: open an app, move a window, control music or wait a few seconds.
- **Control music and sound.** Direct control of TIDAL and AIMP, plus the media sessions Windows exposes. Includes system volume and audio output selection.
- **Manage power.** Lock, sleep, restart and shut down, each with a confirmation and 15 seconds to cancel. Wake-on-LAN from the local network if the hardware supports it.
- **Connect your way.** USB, Wi-Fi, or mobile data through Tailscale. No router ports need to be opened.
- **Stay secure.** TLS with exact fingerprint matching, single-use pairing code and per-device revocable access. Diagnostic reports are local files and are not sent anywhere automatically.

## Requirements

- A PC with **64-bit Windows 11**. On Windows ARM it depends on x64 emulation and has not been tested on real hardware.
- A phone with **Android 8.0 or later**.
- For use away from home: Tailscale installed and signed in to the same account on both devices.

## Install

All published versions are betas for now.

1. Go to [GitHub Releases](https://github.com/eddyorlandotp/eddy-deck/releases) and download `EddyDeck-Windows-<version>.zip` and `EddyDeck-Android.apk` from the most recent version.
2. On the PC, extract the whole ZIP; keep the `_internal` and `usb` folders. Run **Instalar.cmd**. A checker opens and verifies Windows, the architecture, the signature and the files before installing. It installs per user and creates the shortcuts.
3. On the phone, install the APK. Android will ask for permission to install apps from outside the Play Store.
4. Open Eddy Deck on both. On Android use **Agregar PC** (Add PC), compare the fingerprint and type the eight-digit code shown on Windows.

## Documentation

The full documentation is in Spanish:

- [Main README](../README.md): daily use, connections, windows, routines, music, power and recovery.
- [User manual](MANUAL-USUARIO.md).
- [What's new in each version](NOVEDADES.md).
- [Tests performed and pending](VALIDACION.md).
- [Architecture and code map](ARQUITECTURA-BETA2.md) and [build environment](ENTORNO-COMPILACION.md).

## Build from source

Plain Python, Java and HTML/CSS/JavaScript. Build Windows before Android, because the APK carries the Windows installer.

```text
python -m venv .build\venv
.build\venv\Scripts\python.exe -m pip install -r requirements.txt
.build\venv\Scripts\python.exe scripts\setup_toolchain.py
.build\venv\Scripts\python.exe -m unittest discover -s tests -v
.build\venv\Scripts\python.exe scripts\build_windows.py
.build\venv\Scripts\python.exe scripts\build_android.py
```

Signing keys are not distributed. A build that generates its own keys has a different Android identity and will not update the official app over its data. See [what is published and what is not](PUBLICACION.md).
