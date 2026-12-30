# Bin Reminders for Home Assistant

A colour-coded household bin checklist with presence-aware mobile reminders, an upcoming collection timeline, and completed/missed collection history.

**Early beta:** the scheduling model has automated tests, but this release has not yet been installed and validated on a clean Home Assistant instance. Install alongside existing automations only for testing; avoid configuring two sets of notifications for the same collection.

## Install via HACS

1. Open HACS, then its three-dot menu → **Custom repositories**.
2. Paste the URL of this GitHub repository, select **Integration**, and add it.
3. Open **Bin Reminders**, choose Download (enable pre-releases if required), and restart Home Assistant.
4. Go to **Settings → Devices & services → Add integration → Bin Reminders**.
5. Follow the configuration form. A new **Bin Reminders** sidebar panel is available after setup.

Requires Home Assistant Core 2026.7 or newer and the Companion App with notification permissions. iOS Live Activities require iOS 17.2 or newer; Android Live Updates require a compatible device and Android version.

This is a HACS custom repository, not yet an approved entry in the default HACS directory.

## Choose a source

- **Automatic:** install/configure [Waste Collection Schedule](https://github.com/mampfes/hacs_waste_collection_schedule), [UK Bin Collection Data](https://github.com/robbrad/UKBinCollectionData), or another calendar integration first. Choose your council and property in that integration, and expose a calendar entity for each bin colour. In Bin Reminders select your council and assign each calendar to its corresponding bin. Dates are retrieved directly from your calendar entities. UK Bin Collection Data exposes a separate calendar per returned waste type and currently supplies the next known collection date; assign each to the correct local bin colour. Optional manually entered dates are displayed as planned, not used to send reminders when the automatic source is unavailable.
- **Manual:** no council integration required. Enter exact collection dates, one per line, as `YYYY-MM-DD, colour` (e.g. `2027-01-06, blue`). Multiple colours can share a date. Change dates from the integration's Configure menu.

Select the bins in your household and the colour of the optional garden bin, or choose none. Garden-bin reminders are off until enabled from the panel. Select up to three Home Assistant person entities and their corresponding Companion App notify actions (e.g. `notify.mobile_app_example_phone`). Use actual services listed in Developer tools → Actions.

## How it works

- The checklist opens at local noon the day before collection and closes at 05:00 on collection day.
- Only residents currently home receive notifications. Each bin has a separate coloured activity. All activities open the same checklist.
- Marking one bin out clears only its notification for the household; remaining bins stay pending.
- At the cutoff, the result is recorded as Out or Missed. Past collections cannot be checked off.
- iOS can expire Live Activities after eight hours; an ordinary actionable evening notification is a fallback, not a guarantee of uninterrupted OS-level display.
- A next-collection countdown and per-bin calendar-health hints make missing dates visible. A date over 21 days away may be normal for seasonal services; check only if unexpected. A successful calendar read does not prove the upstream council feed is fresh.
- The timeline distinguishes verified calendar dates from manually planned dates. It shows only dates actually supplied by the selected source; a council feed that exposes only the next collection cannot provide a verified full-year schedule.
- Tap a bin icon for its guidance. Council rules vary. The icon examples are illustrative; use the official council guidance for definitive accepted materials.

## Council catalogue

The generated directory uses the [ONS local authority districts dataset](https://www.data.gov.uk/dataset/6e7d10d4-f4bf-448b-9965-f01324079d98/local-authority-districts-december-2026-names-and-codes-in-the-uk) and the Waste Collection Schedule provider catalogue. A monthly workflow refreshes the directory; a later authoritative ONS edition can be selected by the maintainer. Directory matches are candidates, not proof of schedule support.

Stockport, Manchester, Bury and Salford have initial council-specific colour profiles. For other councils, choose colours manually and provide their official recycling guidance link. The [Recycle Now locator](https://www.recyclenow.com/recycling-locator) is a postcode-based fallback. There is no verified licensed national bulk dataset of all kerbside material rules in this release.

No household address, account credentials or phone identifiers are part of the published package. The integration reads local Home Assistant entities; any council lookup or external connection belongs to the separately configured source integration.

## Related projects

[Bin Day](https://github.com/danish-din/bin-day-card) offers a compact sensor-based dashboard card. Its useful countdown and feed-health ideas informed these improvements; this project uses its own code and focuses on a shared presence-aware checklist.

## Development

```sh
python -m unittest discover -s tests -v
python -m compileall -q custom_components
node --check custom_components/bin_reminders/frontend/panel.js
node tests/test_panel.cjs
```

Report bugs without including household addresses, entity/device identifiers, tokens, or diagnostics containing personal data.
