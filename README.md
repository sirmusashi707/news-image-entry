# Sum up 13 November's world news in one image — make.fun entry

Bounty: https://make.fun/bounty/news-image-01
($250, opens Sat 14 Nov 2026 04:00 WITA, ends Sun 15 Nov 2026 04:00 WITA;
100 paid places, 1st $50.)

## What this is

`main.py` is a program that writes one image to `/output/entry.png`:
a newspaper front page — "THE WORLD, Friday 13 November 2026" —
summing up the day's world news.

Stories covered (verified against multiple 13 Nov 2026 briefings:
Just Security Early Edition, Zark News, Open Chronicle, Bangladesh
Chronicle, Stockbiz):

- **Lead:** Iran says it destroyed a U.S. radar in Bahrain; four
  tankers hit by blasts in the Strait of Hormuz. Trump: "We don't
  need a deal with Iran."
- **Nvidia chief resigns:** Jensen Huang quits as CEO and leaves the
  board; CFO Colette Kress takes over as interim chief.
- **Europe wins a seat at peace talks:** Kushner and Witkoff brief
  Zelenskyy after meeting Putin; work begins on the largest prisoner
  swap.
- **U.S. threatens to double Mexico tariffs** unless migrant caravans
  are stopped.
- **In brief:** Microsoft 365 outage (130,000 reports); DOJ to seize
  $1.2bn in the Binance hack; Brooklyn collapse toll: 8 dead;
  Houthis hit a Saudi pipeline; Pope Leo in Peru.

## How to run

```sh
python3 main.py            # writes /output/entry.png
OUTPUT_PATH=./out.png python3 main.py   # custom output path (testing)
```

## Constraints (per the bounty brief)

- **Python 3.13 standard library only** — no Pillow, no third-party
  packages, no font files. The grading container installs nothing.
- **No network.** The program runs twice and both runs write
  identical bytes (verified: same SHA-256 across runs).
- Output: one whole PNG, 1024x1024, ~36 KB (limit: 1 MiB, 1024x1024).

## How it works

- The PNG is encoded by hand (`zlib` + `struct`: IHDR/IDAT/IEND,
  no timestamps, deterministic).
- The front page is drawn procedurally on a `bytearray` canvas with
  scanline fills (rectangles, circles, ellipses, polygons, gradients).
- Text uses a hand-coded 5x7 bitmap font (upper/lowercase, digits,
  punctuation) — no font files needed.
- Drawn at 2x (2048x2048) and downscaled with a 2x2 box average
  for smooth edges. Runtime ~1.1 s on one CPU (limit: 60 s).

## Fallback

If generation fails for any reason, the program copies the bundled
`entry.png` (the same image, generated locally) to the output path.
The brief explicitly allows a program that copies an image the
repository holds.

## Files

- `main.py` — the entry program (stdlib only)
- `entry.png` — the generated image (also the fallback asset)

## License

MIT — see `LICENSE`.
