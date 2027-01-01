# nano_pk (fork for Nano.2, firmware V14.0HAR.r)

Home Assistant integration for Hargassner pellet heating systems with Touch Tronic (touch-screen control).

It reads the current state of the heater directly over your local network. No internet gateway and no cloud account are needed for that.
The local connection is read-only. If you want to control the heater as well, you can switch on [control through the Hargassner portal](#control-optional).

> **This is a fork.** The original integration was written by **Tobias Heimann ([TheRealKillaruna](https://github.com/TheRealKillaruna))**: [TheRealKillaruna/nano_pk](https://github.com/TheRealKillaruna/nano_pk).
> If you do not have a Nano.2 with firmware V14.0HAR.r, the original is probably the better choice.

> **The changes in this fork are vibe-coded.** They were written by an AI assistant (Claude by Anthropic) on request of the fork owner, not by an experienced developer. The new message format was checked with a single heater, a Nano.2 25. Control through the portal was only tested with a simulated portal so far. Use it at your own risk and compare the values with the display of your heater.

---

## What this fork adds

- Message format `NANO_V14R` for firmware V14.0HAR.r. The heater sends 127 values per line, but its own SD card log describes only 125. The two undocumented values are included in the template.
- Parameter set `NANO2`: only the values that matter for a system with buffer, one heating circuit, hot water and solar. The selection is in [`profiles.py`](custom_components/nano_pk/profiles.py).
- Binary sensors for buffer pump, heating circuit pump, pellet suction and solar/external heat release (`NANO2` only)
- State of heating circuit 1 as text (`NANO2` only)
- Boiler states "Filling start", "Filling" and "Manual mode"
- Optional control through the Hargassner portal: operating modes, solar mode, temperatures and hot water charge
- Heat output in kWh, with adjustable heating value and efficiency
- Texts for almost 300 error numbers in English and German
- Setup dialog in English and German
- Incomplete lines and lost connections are handled, and the log shows how many values were expected and received

---

## Installation

### Marketplace (Home Assistant 2026.11 or newer)

HACS became part of Home Assistant in version 2026.11 and is now called Marketplace.

1. Go to **Settings → Marketplace**.
2. Select **Add from link** in the upper-right corner.
3. Enter `https://github.com/Freshme4t/nano_pk` and select **Add**. If you are asked for the type, choose **Integration**. If GitHub is not connected yet, Home Assistant asks you to connect it now.
4. Open **Hargassner Nano-PK** and select **Install**.
5. Restart Home Assistant.
6. Go to **Settings → Devices & services → Add integration** and search for **Hargassner Nano-PK**.
7. Enter the IP address of your heater and check the other settings.

This fork and the original use the same integration name (`nano_pk`), so only one of them can be installed at a time.

### HACS (Home Assistant 2026.10 or older)

Open **HACS → ⋮ → Custom repositories**, add `https://github.com/Freshme4t/nano_pk` as type **Integration**, download it and continue with step 5 above.

### Manual installation

1. Copy the folder `custom_components/nano_pk` from this repository to `config/custom_components/nano_pk`.
2. Restart Home Assistant and continue with step 6 above.

### YAML (deprecated)

```yaml
nano_pk:
  host: 192.168.0.10
  msgformat: NANO_V14R
  devicename: Hargassner
  parameters: NANO2
  language: DE
```

The YAML settings are imported once at the first start. After that, use **Reconfigure** in the menu of the integration.

---

## Configuration

| Parameter | Default in the dialog | Default in YAML | Description |
|---|---|---|---|
| `host` | – | – | IP address of the heater, shown on its touch screen. Required. |
| `msgformat` | `NANO_V14R` | – | Message format, depends on the firmware version shown on the touch screen: `NANO_V14K`, `NANO_V14L`, `NANO_V14M`, `NANO_V14N`, `NANO_V14N2`, `NANO_V14O3` or `NANO_V14R`. For other versions see below. Required. |
| `devicename` | `Hargassner` | `Hargassner` | Name of the device in Home Assistant |
| `parameters` | `NANO2` | `STANDARD` | `STANDARD`: the most important sensors. `FULL`: every value the heater sends. `NANO2`: curated set, see above. |
| `language` | `DE` | `EN` | Language of the state texts: `EN`, `DE` or `FR`. With `NANO2` it also sets the entity names (German for `DE`, otherwise English). |
| `unique_id` | `1` | `1` | Only change this if you have more than one heater. |

### Options

Open the integration under **Settings → Devices & services** and select **Configure**.

| Option | Default | Description |
|---|---|---|
| Heating value | 4.8 kWh/kg | Energy in the pellets. Used for *Energy consumption* and *Heat output*. |
| Efficiency | 90 % | Used for *Heat output* only: pellets × heating value × efficiency |
| Email and password | empty | Credentials for [web.hargassner.at](https://web.hargassner.at). Only needed for control, see below. |

Set heating value and efficiency once at the beginning. A later change also changes the total, and the energy statistics then show a jump. Use either *Energy consumption* or *Heat output* in the energy dashboard, not both.

---

## Control (optional)

The local port of the heater does not accept commands. Control therefore goes through the Hargassner cloud, the same way as the Hargassner app. It is **off by default**: without credentials the integration never contacts the cloud. The measured values are always read locally, even if control is switched on or the cloud is down.

**To switch it on:** set *Freigabe Fernsteuerung* (parameter 21b) on the heater to active, then enter email and password for web.hargassner.at in the options. To switch it off, clear the email.

Only the settings that the portal offers for your heater appear:

- **Heater program:** off, boiler (hot water only), automatic, stop firing
- **Heating circuit mode:** off, automatic, heating, 1x heating, reduction, 1x reduction
- **Solar mode**
- **Numbers:** temperature correction, room temperatures, steepness, switch-off limits, hot water target, pellet stock
- **Buttons:** one-time hot water charge, confirm messages

The list under **Parameter** in the portal is available too. On a Nano.2 these are:

- **Time programs** for hot water, heating circuit and pellet filling. They are text fields: `05:45-12:00, 15:00-23:00`. Only quarter hours are possible, and `-` means no time range. Weekly programs with different times per day are not supported.
- **Holiday mode**
- **Points in time:** firing off, chimney sweeper
- **Numbers:** room temperatures, switch-off limits, remote control lock after use of the display, and others
- **Allow remote maintenance** and **allow remote control** are disabled by default and can be enabled in the entity settings. If you switch off remote control, Home Assistant is locked out, and you have to switch it on again at the heater.

Good to know:

- These entities change your real heating system. With the programs *off* and *boiler* the radiators stay cold.
- A change takes a moment. The integration checks the result after 20 seconds and otherwise reads the portal every 5 minutes, the parameter list every 30 minutes.
- The button for the hot water charge is shown for every hot water tank, even if the portal does not announce it. Your heater may refuse it.
- Manual mode and starting the pellet suction are not possible, because the portal does not offer them.
- The credentials are stored in the configuration of Home Assistant and therefore also in its backups.
- The interface of the portal is not documented by Hargassner and can change at any time.

---

## Other models or firmware versions

1. Enable **SD logging** on the touch screen and insert an SD card for a few seconds.
2. Look for a file named `DAQ00000.DAQ` (or similar) on the card.
3. Open it in a text editor and copy the section from `<DAQPRJ>` to `</DAQPRJ>` at the very beginning, including both tags.
4. Choose `custom` as message format in the setup dialog and paste the section in the next step. In YAML, put it in quotes: `msgformat: "<DAQPRJ>…</DAQPRJ>"`.
5. Use the parameter set `FULL` first to see which values are available.

---

## Troubleshooting

- **All sensors stay unknown:** Look for `nano_pk` under **Settings → System → Logs**. A message like `Expected 125 values, received [127]` means that the message format does not match your firmware.
- **A setting is missing:** Open the integration, choose **⋮ → Download diagnostics** and check which widgets and parameters the portal offers. Credentials, names and addresses are left out, but read the file before you publish it.
- **Cannot connect:** Check the IP address. The heater must be connected to your network, and port 23 must be reachable from Home Assistant.

**Security:** Port 23 of the heater has no password. Never make it reachable from the internet. Do not publish complete SD card logs, because they contain serial numbers and the system code of your heater.

---

## Credits

- **[Tobias Heimann (TheRealKillaruna)](https://github.com/TheRealKillaruna)**: author of the original integration. Almost everything here is his work.
- **[Jahislove](https://github.com/Jahislove)**: his project [Hargassner](https://github.com/Jahislove/Hargassner) helped the original author to understand the messages sent by the heater.
- **Contributors to the original:** [kreiseder](https://github.com/kreiseder), [gerherha](https://github.com/gerherha), [luitner](https://github.com/luitner) and [mducommun](https://github.com/mducommun)

Additional sources for this fork:

- **[bauer-group/IP-HargassnerIntegration](https://github.com/bauer-group/IP-HargassnerIntegration)** (MIT License): error texts and the idea for the heat output
- **[knirzinger/hargassner-ha](https://github.com/knirzinger/hargassner-ha)** and **[gdepouilly/hargassner](https://github.com/gdepouilly/hargassner)**: showed how the Hargassner portal works and which settings it offers. The code for the portal in this fork was written from scratch.
- **[rs77760/ha-hargassner-control](https://github.com/rs77760/ha-hargassner-control)** (MIT License): showed how the parameter list of the portal is read and changed
- **[VierNeunStein/hargassner_nano](https://github.com/VierNeunStein/hargassner_nano)**: pointed to the undocumented values in the data of related heaters
- **[juergenschorb/hargassner-modbus](https://github.com/juergenschorb/hargassner-modbus)**: meaning of the state codes of boiler and heating circuit

This is an unofficial project. It is not affiliated with or supported by Hargassner.

---

## Feedback

Please report problems with this fork to the fork owner and not to the original author.
Feedback on the original integration is welcome in its [thread in the Home Assistant community forum](https://community.home-assistant.io/t/hargassner-heating-integration/288568).

---

## License

Licensed under the [Apache License 2.0](LICENSE), the same license as the original project.
Copyright 2021 Tobias Heimann. Changes in this fork: copyright 2026 Freshme4t. See [NOTICE](NOTICE) for the list of changes and for the MIT License of the error texts by BAUER GROUP.
