# Family e-ink calendar (reTerminal E1002)

Every day at 5am and noon (Pacific) a GitHub Action reads your Google calendars,
draws the next 7 days as 480x800 pages, snaps them to the six colors of the
Spectra 6 panel, and publishes PNGs to GitHub Pages. The reTerminal wakes at
5:30 and 12:30, downloads the pages, shows page 1, and goes back to deep sleep.
Buttons: right white = next page, left white = previous, green = page 1.

Colors: up to three kids (blue, yellow, green), two parents (red, dashed outline),
Family solid outline. Two names in a title give a split block (e.g. St+C).
`config.yaml` in the repo holds placeholder names. Put your real version (names,
colors, excluded titles, title cleanup) in the `CALENDAR_CONFIG` secret; when set it
replaces the file, so personal details never appear in the public repo.

## Reminders

Start a calendar event's title with `**` and it becomes a reminder: it shows at the top
of its day with no time, in a dashed row with a bell. Name a person in the title
(`**Alex - Take trumpet`) to get their color chip; otherwise it's a family-wide reminder.
An all-day `**` event repeats on every day it covers.

## Filler picture

When a page has a big empty gap at the bottom (at least ~110 px tall), `assets/filler.png`
is drawn there, resized to fit and snapped to the panel's six colors at build time.
Replace that file to change the picture (about 452 x 260 px works best, 1.7:1).
Turn it off with `filler: {enabled: false}` in the config; `min_height` / `max_height` (px) tune it.

## Setup

1. **Secret iCal addresses.** In Google Calendar > Settings > (each calendar) >
   *Integrate calendar* > *Secret address in iCal format*. You need Family,
   the kids' calendar (and a second copy if you use two), and a personal one.
   The Workspace calendar may have this disabled by the admin; if so, the
   fetch step will need the Calendar API with OAuth instead.
2. **Create a public GitHub repo** and push this folder. (Free GitHub Pages needs
   a public repo. The pages sit under a long random path, but anyone who has the
   link can see your schedule. Don't commit the iCal URLs.)
3. **Repo secrets** (Settings > Secrets and variables > Actions):
   `ICAL_FAMILY`, `ICAL_KIDS`, `ICAL_KIDS2`, `ICAL_PARENT`, `CALENDAR_CONFIG`
   (paste your whole private config.yaml), and `PUBLISH_TOKEN`
   (any long random string, e.g. `openssl rand -hex 16`).
4. **Pages:** Settings > Pages > Source = *GitHub Actions*.
5. **Run it:** Actions > *Publish calendar pages* > Run workflow. Open
   `https://<user>.github.io/<repo>/<PUBLISH_TOKEN>/` to see the preview.
6. **Flash the device.** Start from Seeed's reTerminal E1002 ESPHome example
   (Firmware Hub), merge in `esphome/reterminal-calendar.yaml`, copy
   `secrets.yaml.example` to `secrets.yaml` and fill it in.
   **Test first with a single static image** before trusting the sleep logic.

## Local test

    pip install -r requirements.txt && playwright install chromium
    python src/build.py --sample sample/events.json --now 2026-12-11T05:00 --out out

`out/preview*.png` shows what the panel should look like; `page*.png` is what the
device downloads (800x480, already rotated).

## Known limits

- The ESPHome YAML is **untested on hardware**; names of options may need small
  fixes for your ESPHome version.
- `pages_total` in the YAML is fixed at 2. If a busy week makes 3 pages, change it
  (or read `manifest.json`).
- Google's iCal feeds can lag a few minutes to hours behind edits.
- Past events today are hidden; the "TODAY" header marks the current day.
