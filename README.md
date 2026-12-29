# Tide

**Configure Turtle Beach peripherals on Linux.** Tide is an independent community project built with Python and Qt, developed on CachyOS with KDE Plasma 6. This first alpha has a German interface.

[Deutsche Anleitung](README.de.md) · [Report a device](https://github.com/Setochanno1/Tide/issues/new/choose) · [Contributing](CONTRIBUTING.md)

![Kone II lighting editor with three selectable zones and a Northern Lights preview](lighting.png)

## Device support

| Device | Available in 0.34-alpha.1 | Limits |
| --- | --- | --- |
| Kone II wired · `10f5:5008` | Three RGB zones, lighting presets, button test, six software DPI stages, Easy-Shift and macros | Scaling and remapping require local calibration. No firmware or onboard profile edits. |
| Vulcan II Max · `10f5:501c` | USB detection, 105-key German ISO test, local lighting preview | No keyboard RGB output or remapping yet. |
| Atlas Air | Guidance for Neap | No direct headset controls yet. |

## Run Tide

On CachyOS or Arch Linux, install the packages and start Tide as a regular user.

```bash
sudo pacman -S --needed git python pyside6 python-evdev
git clone https://github.com/Setochanno1/Tide.git
cd Tide
python3 tide.py
```

On other Linux distributions, use Python 3.11 or newer from the project directory. Building evdev may require a C compiler and Linux and Python headers.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python tide.py
```

Tide opens without hardware. The keyboard test only responds while the test field has focus. It accepts events from any keyboard and does not save a typing history. Your desktop may intercept system shortcuts.

![German ISO keyboard test showing held and previously pressed keys using simulated input](keyboard.png)

## Before applying settings

- **Lighting** — Under *Maus → Beleuchtung*, choose a preset and click *Übernehmen*. Close other RGB controllers first. Keep Tide running. *Tide-Licht stoppen* requests a return to device lighting. Disconnection or a hard exit can prevent restoration.
- **Permissions** — Never run Tide as root. The mouse tools need access to the relevant hidraw and event nodes. Software input also requires write access to `/dev/uinput`. Avoid granting system-wide access. KDE controls use `kcmshell6` and `busctl`.
- **Calibration** — In *Mehr → Zeiger & Sensor*, read the mouse profile and measure each of the four physical stages over the same known distance. Create a private `calibration.local.json` beside `tide.py`. Use `tables` for the two five-integer raw rows and `measured_dpi` for the four measured DPI integers in stage order. Restart Tide. Raw values are not DPI. Missing or unmatched calibration disables scaling and remapping.
- **Input** — Macros go to the active window. To stop input remapping, press **Right + Middle + Back** together or use *Mehr*. Switching profiles stops remapping and discards unapplied DPI edits.

## Help add a device

Open an issue with the model, connection type, USB vendor and product IDs and the feature you need. Leave out serial numbers, input captures and personal profiles. See [security guidance](SECURITY.md). New models start with detection only.

Run the suite with `QT_QPA_PLATFORM=offscreen python3 -m unittest -v`. The additional `python3 rgb_linux_check.py` check uses a C compiler and pipes on Linux x86-64. Simulated tests do not establish hardware compatibility.

## License

Tide is licensed under the [GNU General Public License, version 3 only](LICENSE) (GPL-3.0-only). Tide is not affiliated with or endorsed by Turtle Beach.
