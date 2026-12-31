# Education feed

Short, curated lesson text for the guest app's Academy, Why? pages and guides. **This repository is public.** Education only: no trading rules, balances, alerts or private notes.

## Publishing an update (instructions for ChatGPT)
1. Never add the research database, the full HTML guide, private notes or anything from a private call. Only `parts/*.json` and `manifest.json` change.
2. Run `python3 tools/make_update.py Analyst-Research.sqlite --version 39`, with the number of your research version. It must be higher than the published one. It reads the view `education_feed_v1`, drops research notes, skips anything already published and writes one small file plus a new `manifest.json`.
3. If it says "Nothing new", stop.
4. Commit the new file in `parts/` to `main` first. Read it back and check it is byte for byte the same.
5. Commit `manifest.json` last. The app looks only at the manifest, so nothing changes before this step.
6. Never edit or delete a published file in `parts/`. Correct a mistake with a new version.
7. To undo a version: `python3 tools/make_update.py --rollback-to 35`, then commit `manifest.json`.

## Rules the app enforces
- Plain sentences only: no HTML, links, hidden characters or trading instructions.
- Videos: `BCBacker` or `ScientificInvestor`, an 11-character video id, whole seconds, a real date, transcript evidence.
- The version always goes up. Each file must match its SHA-256. Losing more than 40% of the content needs `"rollback": true`.
- One video moment may be used by several lessons. Give one example per `slug`; each lesson keeps its own wording and `role`. The same moment twice in one lesson is a duplicate.
- One broken item rejects the whole version. The app keeps the last version that worked.

The live guides speak only about the chart on screen. A new lesson appears in the Academy and as "From the research" inside every matching Why? page, including the guides' own. `guide_tips` are checked and stored but not shown in the live guides.

Optional fields: `topics` (which pages an item belongs to, required for a new `slug`), `role: "counterexample"` on an example, and `guide_tips`: `{"slug","theme":"Blue"|"Orange","text"}` with at most 150 characters.
Topics: fib, volume, turn, break-up, break-down, failed, averages, momentum, macd, divergence, bottom, top, sweep, close, floor, frames, ratio, cycles, roadmap, breadth, exits.
