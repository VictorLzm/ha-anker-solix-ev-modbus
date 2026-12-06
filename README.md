# Anker SOLIX EV Charger (Modbus TCP) for Home Assistant

*English · [Français](README.fr.md)*

> 🧪 **BETA: pre-release software, still being tested. Expect bugs; do not rely on it for safety.**
>
> ⚠️ **Unofficial project, not affiliated with Anker. Provided free of charge "as is", without any warranty. Use at your own risk.**
> Read [DISCLAIMER.md](DISCLAIMER.md) before installing. MIT license ([LICENSE](LICENSE)).

Local integration for the **Anker SOLIX V1 Smart EV Charger (A5191)**. No YAML: enter the charger's IP and you are done. No cloud, no account.

## Installation
1. In the Anker app: charger > Settings > Integrations > turn on **Modbus TCP**, note the IP address.
   **Also set the current limit in the Anker app** to a value that suits your installation: if Home Assistant stops, the charger reverts to its own settings after 120 s, and that limit is the one that applies.
2. Install the integration:
   - **HACS**: [![Open your Home Assistant instance and open this repository in HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=VictorLzm&repository=ha-anker-solix-ev-modbus&category=integration)

     or by hand: HACS > ⋮ > Custom repositories > add `https://github.com/VictorLzm/ha-anker-solix-ev-modbus`, type *Integration* > install, then restart Home Assistant.
   - **Manual**: copy `custom_components/anker_solix_ev` into `config/custom_components/`, then restart Home Assistant.
3. [![Open your Home Assistant instance and start setting up the integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=anker_solix_ev)

   or by hand: Settings > Devices & services > Add integration > **Anker SOLIX EV Charger** > enter the IP, then choose the maximum current and accept the warning, and finally choose what to log, when and for how long (the defaults are fine).

The charger accepts only **2 Modbus clients** at a time: remove any YAML `modbus:` hub that already points to it.

## Features
- Sensors: status, power, current, voltage, session energy and duration, configured max power, peak power reached during the session, temperature, CP signal, log file size.
- Controls: **Max charging current** slider in A, the charger's own unit (from 6 A up to your chosen limit), linked to a **Max charging power (equivalent)** field in kW: change either one and the other follows (kW is rounded down to whole amps). **Charging** switch (start / stop).
- **Maximum current chosen by the user** at setup (and in the options), with a **safety warning to accept**: the current must suit the electrical installation (cable, breaker, RCD, contracted power) and the user alone is responsible for it. Raising the limit asks for acceptance again; lowering it does not. Every acceptance (date, terms version, chosen limit) is kept in a history in the Home Assistant configuration.
- The charger is never left above that limit, even when it resets itself to full power after a loss of communication.
- The "configured max power" sensor is indicative: setpoint × 230 V × phases (single-phase: 16 A ≈ 3.7 kW, 32 A ≈ 7.4 kW).
- `anker_solix_ev_session` event (`type: session_start | session_end`) for your automations.

## Log
Set at setup, then in **Configure > Log**. Open it with the device's **Open the log** button: a notification appears with a download link (CSV) valid for one hour.

- Pick the data to log, written to `config/anker_solix_ev/<serial number>.csv` (`;` separator).
- Every X minutes / hours / days, and/or at fixed times (`08:00, 13:00, 20:00`), and/or at the start and end of each charge.
- Keep it for X days / weeks / years, or `0` = since creation.
- Log language: English, French or Spanish (column headers, events, statuses; decimal comma in French and Spanish, for Excel).
- At the bottom of the log settings, an **estimate of the log size**: rows a day, maximum size with the chosen retention, or MB per year when everything is kept, and days until the alert. To recalculate it after a change, tick "Only recalculate the estimate" and click Submit: nothing is saved while the box is ticked.
- Above N MB (20 MB by default), a **repair** appears in Settings > Repairs: download a copy, then raise the threshold or shorten the retention in a few clicks. A "Log file size" sensor is there for your own alerts.
- If you change the list of logged data, the previous file is kept under another name.

## Registers
Based on Anker's V1.0.0 protocol, with gains corrected on real hardware (current ×10, temperatures ×10, setpoint 21001 in 0.1 A). Tested only on a **single-phase** A5191, firmware 1.0.6. **Three-phase installations have not been tested**: values and kW conversions may be wrong there. Reports are welcome.

**Modbus only.** The integration does nothing more than use the Modbus TCP interface that Anker provides and documents for its charger: it reads its registers and writes only the settings Anker exposes for that purpose (start/stop, maximum current). No cloud, no firmware change, no hidden function.

## Tests
`python tests/test_anker.py` (with a Python environment where Home Assistant is installed).

## Legal notice
Free, volunteer, non-commercial open-source project, not affiliated with or endorsed by Anker Innovations; "Anker" and "SOLIX" are trademarks of their owners. Software provided "as is", without warranty; to the extent permitted by law, the authors are not liable for damage arising from its use. The power setting is the user's sole responsibility and does not replace electrical protection devices. Not intended for public charging points or professional use. Full terms (EN / FR): [DISCLAIMER.md](DISCLAIMER.md).

## Credits
The Modbus register addresses were cross-checked with the community projects [ha-anker-solix-v1-modbus](https://github.com/ChristophGoth/ha-anker-solix-v1-modbus) and [homeassistant-anker-solix-ev](https://github.com/blasteffect/homeassistant-anker-solix-ev), then verified on a real charger. No code from these projects is reused. Anker's protocol document is not redistributed. The icon (`brand/`) is original artwork made for this project, under the same MIT license; it uses no manufacturer logo.
