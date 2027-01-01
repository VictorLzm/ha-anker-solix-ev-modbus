# Anker SOLIX EV Charger (Modbus TCP) for Home Assistant

*English · [Français](README.fr.md)*

[![Downloads](https://img.shields.io/github/downloads/VictorLzm/ha-anker-solix-ev-modbus/total?label=downloads)](https://github.com/VictorLzm/ha-anker-solix-ev-modbus/releases) [![Latest release](https://img.shields.io/github/v/release/VictorLzm/ha-anker-solix-ev-modbus)](https://github.com/VictorLzm/ha-anker-solix-ev-modbus/releases/latest)

>
> ⚠️ **Unofficial project, not affiliated with Anker. Provided free of charge "as is", without any warranty. Use at your own risk.**
> Read [DISCLAIMER.md](DISCLAIMER.md) before installing. MIT license ([LICENSE](LICENSE)).

Local integration for the **Anker SOLIX V1 Smart EV Charger (A5191)**. No YAML: enter the charger's IP and you are done. No cloud, no account.

## Installation
1. In the Anker app: charger > Settings > Integrations > turn on **Modbus TCP**, note the IP address.
   **Also set the current limit in the Anker app** to a value that suits your installation: if Home Assistant stops, the charger reverts to its own settings after 120 s, and that limit is the one that applies.
<!-- ha-marketplace:exclude-start -->
2. Install the integration:
   - **Home Assistant 2026.11 or later**, with the built-in Marketplace: [![Open your Home Assistant instance and open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=VictorLzm&repository=ha-anker-solix-ev-modbus&category=integration)

     or by hand: Settings > Marketplace > **Add from link** > paste `https://github.com/VictorLzm/ha-anker-solix-ev-modbus` > install. The Marketplace asks you to connect a GitHub account to add it, then to find its updates.
   - **Older versions** (2025.9 to 2026.10), with HACS: [![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=VictorLzm&repository=ha-anker-solix-ev-modbus&category=integration)

     or by hand: HACS > ⋮ > Custom repositories > add `https://github.com/VictorLzm/ha-anker-solix-ev-modbus`, type *Integration* > install, then restart Home Assistant.
   - **Manual**: copy `custom_components/anker_solix_ev` into `config/custom_components/`, then restart Home Assistant.
<!-- ha-marketplace:exclude-end -->
3. [![Open your Home Assistant instance and start setting up the integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=anker_solix_ev)

   or by hand: Settings > Devices & services > Add integration > **Anker SOLIX EV Charger** > enter the IP, then choose the maximum current and accept the warning, choose what to log, when and for how long, and finally which phones to alert (the defaults are fine).

The charger accepts only **2 Modbus clients** at a time: remove any YAML `modbus:` hub that already points to it.

**The charger's IP has changed?** Do not delete the integration: repeat step 3 with the new IP. Home Assistant recognizes the charger, saves the new address and keeps your settings. To avoid this, reserve a fixed IP for the charger in your router.

## Features
- Sensors: status, power, current, voltage, session energy and duration, total energy charged (add it to the Energy dashboard, as a device), configured max power, peak power reached during the session, temperature, charger-car link (control pilot), car connected or not (not yet checked with a real car), log file size.
- Controls: **Max charging current** slider in A, the charger's own unit (from 6 A up to your chosen limit), linked to a **Max charging power (equivalent)** field in kW: change either one and the other follows (kW is rounded down to whole amps). **Charging** switch (start / stop); it stays on while the car pauses the charge.
- **Maximum current chosen by the user** at setup (and in the options), with a **safety warning to accept**: the current must suit the electrical installation (cable, breaker, RCD, contracted power) and the user alone is responsible for it. Raising the limit asks for acceptance again; lowering it does not. Every acceptance (date, terms version, chosen limit, limit stated for the Anker app) is kept in a history in the Home Assistant configuration.
- The charger is never left above that limit, even when it resets itself to full power after a loss of communication. A lower value set with the slider is not remembered after such a loss: for a lasting cap, lower the limit in the options.
- The "configured max power" sensor is indicative: setpoint × 230 V × phases (single-phase: 16 A ≈ 3.7 kW, 32 A ≈ 7.4 kW).
- `anker_solix_ev_session` event (`type: session_start | session_end`) for your automations.
- **Phone notifications** (optional, in the setup or in Configure): charge finished, charger error, another charger at the same IP. You choose the devices and the alerts; nothing is sent until a device is chosen. The charger's name, location and IP address are only included if you allow it. Needs the Home Assistant app and Home Assistant 2026.5 or later; messages may go through the notification servers of Google or Apple.
- **Download diagnostics** (device page, ⋮ menu): settings and the last reading in one file to attach to a bug report; the IP address, the serial number and the chosen phones are hidden.

## Log
Set at setup, then in **Configure > Log**. Open it with the device's **Log download link** button: a notification appears (bell 🔔, bottom left) with a download link (CSV) valid for one hour.

- Pick the data to log, written to `config/anker_solix_ev/<serial number>.csv` (`;` separator).
- Every X minutes / hours / days, and/or at fixed times (`08:00, 13:00, 20:00`), and/or at the start and end of each charge. The "every X" count starts again when Home Assistant restarts: for one line a day or less, use fixed times.
- Keep it for X days / weeks / years, or `0` = since creation.
- Log language: English, French or Spanish (column headers, events, statuses; decimal comma in French and Spanish, for Excel).
- At the bottom of the log settings, an **estimate of the log size**: rows a day, maximum size with the chosen retention, or MB per year when everything is kept, and days until the alert. It updates live with every change, before you save.
- Above N MB (20 MB by default), a **repair** appears in Settings > Repairs: download a copy, then raise the threshold or shorten the retention in a few clicks. A "Log file size" sensor is there for your own alerts.
- If you change the list of logged data or the language, the previous file is kept under another name, with no time limit: remove it by hand from `config/anker_solix_ev`.
- If the log cannot be written (disk full, for example), a notification appears in Home Assistant. Charging goes on.

## Registers
Based on Anker's V1.0.0 protocol, with gains corrected on real hardware (current ×10, temperatures ×10, setpoint 21001 in 0.1 A). Tested only on a **single-phase** A5191, firmware 1.0.6. **Three-phase installations have not been tested**: values and kW conversions may be wrong there. Reports are welcome.

**Modbus only.** The integration does nothing more than use the Modbus TCP interface that Anker provides and documents for its charger: it reads its registers and writes only the settings Anker exposes for that purpose (start/stop, maximum current). No cloud, no firmware change, no hidden function.

## Tests
`python tests/test_anker.py` (with a Python environment where Home Assistant is installed).

To try the integration without a real charger: `python tests/fake_charger.py`, then add it in Home Assistant with the IP `127.0.0.1` and port `5020`. Type `start`, `amps 32`, `refuse`… to drive it.

## Legal notice
Free, volunteer, non-commercial open-source project, not affiliated with or endorsed by Anker Innovations; "Anker" and "SOLIX" are trademarks of their owners. Software provided "as is", without warranty; to the extent permitted by law, the authors are not liable for damage arising from its use. The power setting is the user's sole responsibility and does not replace electrical protection devices. Not intended for public charging points or professional use. Full terms (EN / FR): [DISCLAIMER.md](DISCLAIMER.md).

<details>
<summary>Full terms of use (version 2027-01-01)</summary>

*Copy of [DISCLAIMER.md](DISCLAIMER.md), which is the reference text.*

By installing, configuring or using this integration, you confirm that you have read, understood and accepted these terms. If you do not accept them, do not install or use it. During setup, the integration asks you to accept these terms explicitly and records each acceptance (date, terms version, chosen limit, limit stated for the Anker app) in your Home Assistant configuration.

#### 1. Nature of the project
1.1. This integration is **free and open-source software**, released under the MIT license (`LICENSE` file), developed by volunteer contributors acting **in a non-professional capacity** and **outside the course of any commercial activity**.
1.2. It is made available **entirely free of charge**. It is not sold. No paid service, contractual support or maintenance is offered. No personal data is collected in return.
1.3. The authors have no obligation to fix, update or respond.

#### 2. No affiliation; trademarks
2.1. This project is **independent**. It is not affiliated with, endorsed, sponsored or supported by Anker Innovations Limited or its subsidiaries.
2.2. "Anker" and "SOLIX" are trademarks of their respective owners, mentioned solely to state compatibility, with no claim of rights.
2.3. The integration only uses the **Modbus TCP interface that the manufacturer provides** and asks users to enable in its app. It only reads that interface's registers and writes only the settings the manufacturer exposes for that purpose (start/stop, maximum current). It does not modify the firmware, uses no online service and circumvents no protection measure. It neither includes nor redistributes any manufacturer document.

#### 3. Risk information
You are informed that this integration sends commands to **high-power electrical equipment**, including start, stop and charging-current settings. An unsuitable setting, a software error, a wrong register address or a firmware change by the manufacturer may in particular cause:
- overload, cable overheating and a risk of fire;
- tripped protection devices or power outages;
- a charge that is interrupted, missing or different from what you expect;
- excess electricity consumption or cost;
- inaccurate or incomplete measurements or logs.

The software is in **beta**: it is still being tested and may contain errors. It has only been tested on a **single-phase** A5191 charger; **three-phase operation has not been verified**.

The register addresses used come from community work and observation. They have not been validated by the manufacturer.

#### 4. No warranty
TO THE FULLEST EXTENT PERMITTED BY APPLICABLE LAW, THE SOFTWARE IS PROVIDED **"AS IS" AND "AS AVAILABLE"**, WITHOUT WARRANTY OF ANY KIND, EXPRESS, IMPLIED OR STATUTORY, INCLUDING ANY IMPLIED WARRANTY OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE, TITLE, NON-INFRINGEMENT, ACCURACY, AVAILABILITY OR ERROR-FREE OPERATION. THE ENTIRE RISK AS TO THE QUALITY AND PERFORMANCE OF THE SOFTWARE IS WITH YOU.

#### 5. User responsibilities
5.1. You alone are responsible for:
- the **charging power and current you choose**, which must suit your installation (cable cross-section, dedicated circuit breaker, suitable residual-current device, contracted power);
- the **compliance of your installation** with applicable codes and regulations, and its inspection by a **qualified electrician**;
- supervising the charge, your vehicle and your installation;
- the automations, scripts and settings you create;
- keeping and securing the logs stored on your server.

5.2. **The lower the current you choose, the wider the safety margin** (cables and protective devices heat up less) **and the slower the charge**; the higher it is, the faster the charge, but the more the installation is stressed. Single-phase 230 V guide: 10 A ≈ 2.3 kW, 16 A ≈ 3.7 kW, 32 A ≈ 7.4 kW. When in doubt, choose a low value. A low value does not, however, make a non-compliant or faulty installation safe. Lowering the limit does not require a new acceptance; raising it does.

#### 6. Excluded uses
This integration is not designed for, and must not be used in:
- **publicly accessible charging points** or charging points operated professionally or commercially;
- shared installations (for example in co-owned buildings) without the agreement of the manager and the people concerned;
- any situation where a software failure could endanger people.

#### 7. Not a safety device
The power limit is a **software aid**. It may be bypassed or have no effect, for example after a change made in the manufacturer's app, a loss of communication, a Home Assistant failure or a charger update. It **never replaces** the electrical protection of your installation, which alone must ensure safety.

In particular, if the charger receives no Modbus request for the configured timeout (120 seconds by default), it **reverts to its own settings**, which may go up to its maximum power. You must therefore **also set the current limit in the manufacturer's app** (or have your installer do it) to a value suited to your installation: that limit stays active when Home Assistant is stopped, failing or disconnected.

#### 8. Limitation of liability
8.1. Given the free, volunteer and non-professional nature of the project, and to the fullest extent permitted by applicable law, the authors and contributors shall not be liable for any damage, direct or indirect, material or immaterial, arising from installing, using or being unable to use the integration. This includes in particular damage to the charger, vehicle, electrical installation or property, fire, data loss, excess electricity cost and loss of the manufacturer's warranty.
8.2. **This limitation does not apply** where the law forbids it, in particular in case of gross negligence or wilful misconduct, to personal injury caused by fault, or to any mandatory liability regime that may apply.
8.3. Nothing in these terms deprives users of the mandatory rights granted to them by the law of their country of residence. Some jurisdictions do not allow the exclusion of implied warranties or the limitation of certain damages; in those jurisdictions, the exclusions and limitations above apply only to the extent permitted, and the authors' liability is limited to the smallest amount the law allows.
8.4. You agree that the authors would not have made the software available free of charge without these exclusions and limitations, which reflect a fair allocation of risk.

#### 9. Manufacturer warranty
Using third-party software and enabling Modbus TCP may affect the manufacturer's warranty or support. It is your responsibility to check with the manufacturer before use.

#### 10. Personal data
The integration works only on your local network. It sends **no data** to the authors or any third party. Exception: if you choose devices to alert, notifications go through the Home Assistant app and may travel over the internet and through the notification servers of Google or Apple. This feature is off by default. The authors do not process any of your personal data. Logs are stored only on your Home Assistant server, under your sole responsibility.

#### 11. Modified versions
Any version modified, adapted or redistributed by a third party is the sole responsibility of that third party.

#### 12. Severability
If any provision of these terms is held void or unenforceable, it shall be deemed unwritten, or reduced to the maximum extent permitted, without affecting the validity of the other provisions.

</details>

## Credits
The Modbus register addresses were cross-checked with the community projects [ha-anker-solix-v1-modbus](https://github.com/ChristophGoth/ha-anker-solix-v1-modbus) and [homeassistant-anker-solix-ev](https://github.com/blasteffect/homeassistant-anker-solix-ev), then verified on a real charger. No code from these projects is reused. Anker's protocol document is not redistributed. The icon (`brand/`) is original artwork made for this project, under the same MIT license; it uses no manufacturer logo.
