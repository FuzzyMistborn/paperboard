# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- A **Units** option on the hub (Configure → Hub settings): *Automatic* (follows Home Assistant's
  unit system), *Metric* (°C, m/s, mm, hPa) or *Imperial* (°F, mph, in, inHg). Temperature, wind,
  rain and pressure are converted from whatever unit the weather entity and the role sensors
  report, so mixed sources work. A value in a unit paperboard doesn't know is shown as reported.

- `now_grid` options `cols`, `label`, `value` and `hero` set the number of columns and the text
  sizes of the grid next to the big temperature. The defaults match the old look; see
  `docs/examples/almanac_large.yaml` for a larger-text variant.

### Changed
- Wind and rain are no longer hard-coded to m/s and mm: the unit label follows the Units option.
  The default (*Automatic*) behaves as before on a metric Home Assistant.

## [0.4.1] - 2026-12-14

### Fixed
- Solar forecast bars now fit the forecast interval, so 15- and 30-minute bars no longer
  overlap or extend past the chart edge (#7).
- Core Nord Pool prices appear again. Paperboard no longer sends the unsupported
  `resolution` field when asking for today's and tomorrow's prices (#7).

## [0.4.0] - 2026-12-12

### Added
- Dutch (`nl`): the screen texts, contributed in pull request #5, and Home Assistant's setup,
  options and Repairs dialogs.
- Added an Amazon Kindle 5 panel preset and per-screen image rotation (0°, 90°, 180° or 270°).
- A `uv_index` row for the `now` and `now_grid` widgets: the weather entity's UV index. It is
  not in the default rows, so a layout lists it in `rows` to show it.
- A `fit` option for the `text` widget. When the text does not fit at its `size`, the widget
  tries one size smaller at a time until the text fits. At the smallest size it cuts the text
  with an ellipsis, as before.

### Changed
- The built-in 90° rotation of 15 panel presets is now applied to the image: Amazon Kindle
  (7, 2024, Paperwhite 6th/7th gen and Signature 11th gen, Voyage, Oasis 2, Scribe), Kobo
  Clara 2E, Onyx Boox (Go 7, Go 10.3 Lumi, Nova Air C, Poke 5), Nook Simple Touch and
  Seeed E1004. Before, it was ignored and the docs said to rotate on the client. **If your
  client rotates the image itself, set the screen's Image rotation to 270°** to get the
  old orientation back.

### Fixed
- ENTSO-e: "Price now" showed the day's average price (the state of ENTSO-e's
  average-price sensor, the only one carrying the hourly prices). It now shows the price for
  the current hour from that list. The docs say which ENTSO-e sensor to pick (#6).

## [0.3.1] - 2026-12-04

### Fixed
- On panels smaller than 800×480 (Playdate 400×240, Inkplate 6, the 5.8" Waveshare) small
  text uses Inter at its true size instead of a pixel font that cannot shrink below 12 px, so
  labels no longer get cut off and rows no longer overlap.

## [0.3.0] - 2026-12-01

### Added
- Timeline charts can show the weather forecast's temperature (`temperature`) and
  precipitation (`precipitation`), and the history of any numeric sensor (`history`, bound
  with the new **Chart sensor (history)** role). They share the time axis with price and solar.
- A timeline with nothing to draw (no price, no solar) falls back to temperature and rain,
  so a home without solar or an hourly price still gets a chart. Set `fallback: []` to keep
  the old behaviour of leaving the area out.
- `past_hours` on the timeline starts the axis before now, for sensor history.

### Changed
- Three bundled layouts are now weather layouts: **Newspaper** (`tidningen`), **Bento**
  (`bento`) and **TRMNL** (`trmnl`) chart the forecast temperature and rain instead of price
  and solar, and show today's measured rain. Newspaper shows the calendar where the energy
  rows were. **Energy**, **Timeline**, **Board** and **Almanac** are unchanged. To keep the
  old price chart, copy the 0.2.2 layout file into `paperboard/` under your config folder.

### Fixed
- No "Referenced entities … are missing" warning at Home Assistant start when the weather
  entity has not loaded yet.
- On panels bigger than 800×480 (TRMNL X, Kindle, Inkplate 10) the small pixel-font text now
  scales up in whole multiples, as documented. It stayed at 21 px before, so labels were as
  small as 45 % of their intended size.

## [0.2.2] - 2026-11-21

### Changed
- The "now" section lists "feels like" first and the second temperature (the indoor
  temperature setting) after it. A layout can still set its own order with `rows`.

## [0.2.1] - 2026-11-17

### Fixed
- The price chart no longer crashes when the cheapest hours fall after the end of the chart
  (for example tomorrow evening, once tomorrow's prices are known). The crash removed the
  whole solar and price section from the screen.
- A section that fails to draw is no longer silent: the screen's render error sensor names it
  and the error, and it is logged once as a warning. The rest of the screen is still shown.

## [0.2.0] - 2026-11-09

British English by default, Swedish optional, more languages by contribution. Paperboard is
now in the HACS default list.

### Added
- **British English is the default language**, Swedish is optional, and more languages can be
  contributed with two JSON files ([Add a language](CONTRIBUTING.md#add-a-language)). Every
  text on the screen comes from `i18n/<lang>.json`; anything missing falls back to English.
- A layout's `lang:` accepts any language code; `title` options accept catalog keys.

### Changed
- Layout names follow the language: Timeline, Newspaper, Board, Almanac and Energy in English.
  The ids (`tidslinjen` …) are unchanged, so existing screens keep their layout.
- Numbers use a decimal point in English (2.8°) and a comma in Swedish (2,8°).
- Bundled layouts follow Home Assistant's language everywhere: the chart labels and the
  section titles of Tidningen, Bento and TRMNL were Swedish in English too. A layout `title`
  option can now be one string per language (`{en: Weather, sv: Vädret}`).
- Where a full English label does not fit a narrow cell, a short form is used ("Solar today",
  "Tmrw 07").
- README images are in English (`scripts/readme_images.py`).
- README: install by searching for Paperboard in HACS (with a one-click button); the custom
  repository route stays as a fallback.

### Fixed
- The Swedish "indoor" label said "Uterum" (one home's sunroom); it now says "Inne".

## [0.1.1] - 2026-11-09

Security release, after the HACS review.

### Added
- Every pairing raises a notification with the code the panel shows, its MAC ending and the
  address it came from, so a device that took the pairing window instead of your panel is
  noticed.
- A panel that was paired before and asks to pair again (after a reset) raises a Repairs
  issue telling you to press Pair device, with the address it asked from and the address it
  last checked in from.
- A device on your network that polls more than 10 times in an hour without a valid key
  raises a Repairs issue.

### Security
- The image link's token is no longer in the image entity's attributes (`png_path`,
  `bmp_path`), which every Home Assistant user can read and the recorder keeps. The links are
  now shown in the screen's **Reconfigure** dialog, for admins only. Without a base URL the
  links use Home Assistant's internal URL, which in a bridged Docker container is the
  container's address: set the base URL there. **If you used 0.1.0,
  press Rotate image link once:** the old token is in your recorder history.
- Diagnostics no longer include secrets that the panel's own log lines may quote (image
  token, device key, full MAC), the base URL or the address of a rejected device; they show
  whether a base URL is set, its scheme, and "local" or "remote" instead.
- `/api/log` enforces its 64 kB limit on the bytes actually read (also for a chunked body)
  and keeps at most 500 characters per log field.
- The device `ID` header is capped at 64 characters wherever it is read or stored.
- Pairing also checks the client address a reverse proxy forwards (`X-Forwarded-For`,
  `X-Real-IP`, `Forwarded`, `CF-Connecting-IP`, `True-Client-IP`): a proxy Home Assistant is
  not configured for could otherwise make an internet caller look local.
- A panel that was paired before no longer re-pairs without the pairing window. Its MAC address
  was enough, and any device on the local network can see a MAC, take a key, read the
  dashboard and lock the real panel out. After a factory reset, press **Pair device** once.

## [0.1.0] - 2026-11-09

First public version.

### Added
- Rendering inside Home Assistant: no browser, no add-on, no cloud. Output is exact 1-, 2- and
  4-bit PNG for e-ink panels.
- 7 bundled layouts: Tidslinjen, Tidningen, Bento, Tavlan, TRMNL, Almanackan and Energi.
- Your own layouts and schedules as YAML files in `/config/paperboard/`. Changes are picked up
  within 30 s; errors show in Repairs.
- The TRMNL device API: pairing, image delivery, device logs. It supports TRMNL OG, TRMNL X
  and BYOD panels running TRMNL firmware, with 58 panel models detected automatically.
- An image URL for other clients: ESPHome, Kindle and others.
- Per screen: an image entity, and sensors for battery, Wi-Fi, firmware, last check-in and
  missed check-in.
- The device button steps through the layouts (30-minute hold); a double click returns to the
  schedule.
- Roles: pick once which entity is the weather, price, solar forecast and so on. Every role is
  optional, and each one explains the value it expects.
- The layout field is a dropdown of the bundled layouts and your own files, and also accepts
  a typed name.
- Swedish and English.

### Fixed
- Rendering no longer stalls Home Assistant: resvg runs in a separate process, without threads
  that could block Home Assistant's shutdown.
- The last check-in survives a restart. The missed-check-in alert follows the poll interval
  actually given to the device, so night schedules no longer trigger it.
- Widget spacing scales on large panels such as the TRMNL X.

[Unreleased]: https://github.com/the-louie/paperboard/compare/v0.4.1...HEAD
[0.4.1]: https://github.com/the-louie/paperboard/compare/v0.4.0...v0.4.1
[0.4.0]: https://github.com/the-louie/paperboard/compare/v0.3.1...v0.4.0
[0.3.1]: https://github.com/the-louie/paperboard/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/the-louie/paperboard/compare/v0.2.2...v0.3.0
[0.2.2]: https://github.com/the-louie/paperboard/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/the-louie/paperboard/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/the-louie/paperboard/compare/v0.1.1...v0.2.0
[0.1.1]: https://github.com/the-louie/paperboard/compare/v0.1.0...v0.1.1
[0.1.0]: https://github.com/the-louie/paperboard/releases/tag/v0.1.0
