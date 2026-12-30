# Bin Reminders for Home Assistant

A colour-coded household bin checklist with presence-aware mobile reminders, an upcoming collection timeline, and completed/missed collection history.

**Early beta:** the scheduling model has automated tests, but this release has not yet been installed and validated on a clean Home Assistant instance. Install alongside existing automations only for testing; avoid configuring two sets of notifications for the same collection.

## Install via Home Assistant Marketplace

[![Open Bin Reminders in Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=greenifield-oss&repository=home-assistant-bin-reminders&category=integration)

Home Assistant 2026.11 and later:

1. Open **Settings → Marketplace → Add from link** (top-right).
2. Enter `https://github.com/greenifield-oss/home-assistant-bin-reminders` and select **Add**. If asked, connect GitHub and choose **Integration** as the type.
3. Open **Bin Reminders** from the list and select **Install**. This is a beta release: if necessary, select the repository's version menu or enable its Pre-release entity and switch in Settings → Devices & services → Marketplace. Restart only if Home Assistant asks.
4. Open the guided setup; if a collection provider is missing, the wizard offers links to install one or use manual dates.
5. If the integration setup does not open automatically, go to **Settings → Devices & services → Add integration → Bin Reminders**.
6. Follow the configuration form. A new **Bin Reminders** sidebar panel appears after setup.

On earlier Home Assistant versions (2026.7–2026.10), use **HACS → Custom repositories**, paste the same URL, select Integration, and download the beta. Restart and add the integration under Devices & services.

Requires Home Assistant Core 2026.7 or newer and the Companion App with notification permissions. iOS Live Activities require iOS 17.2 or newer; Android Live Updates require a compatible device and Android version.

This is a custom repository, not yet listed in the default Marketplace catalogue. See the [official Marketplace instructions](https://www.home-assistant.io/integrations/marketplace/#custom-repositories).

## Choose a source

- **Automatic:** install/configure [Waste Collection Schedule](https://github.com/mampfes/hacs_waste_collection_schedule), [UK Bin Collection Data](https://github.com/robbrad/UKBinCollectionData), or another calendar integration first. Choose your council and property in that integration, and expose a calendar entity for each bin colour. In Bin Reminders select your council and assign each calendar to its corresponding bin. Dates are retrieved directly from your calendar entities. UK Bin Collection Data exposes a separate calendar per returned waste type and currently supplies the next known collection date; assign each to the correct local bin colour. Optional manually entered dates are displayed as planned, not used to send reminders when the automatic source is unavailable.
- **Manual:** no council integration required. Enter exact collection dates, one per line, as `YYYY-MM-DD, colour` (e.g. `2027-01-06, blue`). Multiple colours can share a date. Change dates from the integration's Configure menu.

### Guided setup (v0.2)

1. Choose your council and automatic or manual dates.
2. If automatic calendars are not found, the setup wizard links to the council lookup and the collection integrations. Configure your provider in another tab (copy the property-specific URL into its setup if requested), then return and check again. Alternatively choose manual dates.
3. Select only the bins you actually have and which bin, if any, has an optional garden-waste switch.
4. The wizard preselects unique colour matches and offers a named calendar dropdown for each selected bin. Confirm them, or enter manual dates instead.
5. Choose how many people receive reminders, then select each person's name and phone from the discovered lists. No entity IDs or notification action names to type. If no phones are registered, choose dashboard-only and enable reminders later via Configure.

Garden-bin reminders are off until enabled from the panel. Other household settings can be changed in the integration's Configure menu. Council lookups and provider-specific property details remain local; a council's guidance URL is not treated as a live data feed.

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
python -m pip install voluptuous  # required for wizard schema tests
python -m unittest discover -s tests -v
python -m compileall -q custom_components
node --check custom_components/bin_reminders/frontend/panel.js
node tests/test_panel.cjs
```

Report bugs without including household addresses, entity/device identifiers, tokens, or diagnostics containing personal data.
