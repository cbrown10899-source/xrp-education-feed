"""Prepare the next education feed version from the research database. Uses only the Python standard library.

    python3 tools/make_update.py Analyst-Research.sqlite            # new or changed items only
    python3 tools/make_update.py --rollback-to 35                   # go back, as a new higher version

It writes one small file in parts/ and a new manifest.json. Commit parts/ first, then manifest.json last: the manifest is the switch.
Only the curated view education_feed_v1 is read. Research notes are dropped. The database itself must never be added to this repository.
"""
import argparse, datetime, hashlib, json, pathlib, re, sqlite3, sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
MANIFEST, PARTS = ROOT / "manifest.json", ROOT / "parts"
LISTS = {"lessons": ("slug",), "synthetic_replays": ("slug",), "historical_examples": ("slug", "video_id", "seconds"), "guide_tips": ("slug", "text")}
KEEP = {
    "lessons": ("slug", "title", "readout", "watch", "counterexample", "question", "correct", "distractor", "topics"),
    "synthetic_replays": ("slug", "title", "inputs", "answers"),
    "historical_examples": ("slug", "channel", "video_id", "seconds", "published", "asset", "timeframe", "setup", "paraphrase", "evidence", "chart_verified", "role", "topics"),
    "guide_tips": ("slug", "theme", "text", "topics"),
}
MOST_PARTS = 12  # then everything is folded into one file

def dump(o): return json.dumps(o, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
def sha(text): return hashlib.sha256(text.encode()).hexdigest()
def key(name, item): return tuple(item.get(k) for k in LISTS[name])

def read_current():
    if not MANIFEST.exists(): return None, {n: {} for n in LISTS}
    m = json.loads(MANIFEST.read_text())
    return m, collect(m["parts"])

def collect(parts):
    have = {n: {} for n in LISTS}
    for p in parts:
        text = (ROOT / p["file"]).read_text()
        if sha(text) != p["sha256"]: sys.exit(f"{p['file']} was changed after it was published. Stop and restore it.")
        for n in LISTS:
            for item in json.loads(text).get(n, []): have[n][key(n, item)] = item
    return have

def curated(database):
    db = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    if db.execute("pragma integrity_check").fetchone()[0] != "ok": sys.exit("The database is damaged.")
    raw = json.loads(db.execute("select payload from education_feed_v1").fetchone()[0])
    if raw.get("schema") != 1 or raw.get("purpose") != "education_only": sys.exit("Unexpected feed format.")
    out = {n: {} for n in LISTS}
    for n in LISTS:
        for item in raw.get(n, []):
            clean = {k: item[k] for k in KEEP[n] if item.get(k) is not None}
            out[n].setdefault(key(n, clean), clean)  # the first copy wins
    videos, observations = db.execute("select (select count(*) from videos),(select count(*) from observations)").fetchone()
    return out, videos, observations

def write(manifest):
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n")

def entry(m): return {k: m[k] for k in ("version", "published", "videos", "observations", "parts")}

def main():
    a = argparse.ArgumentParser(); a.add_argument("database", nargs="?"); a.add_argument("--version", type=int); a.add_argument("--rollback-to", type=int)
    a = a.parse_args(); now = datetime.datetime.now(datetime.timezone.utc).date().isoformat(); m, have = read_current()
    version = a.version or (m["version"] + 1 if m else 1)
    if m and version <= m["version"]: sys.exit(f"The version must be higher than {m['version']}.")
    history = ([entry(m)] + m.get("history", []))[:10] if m else []
    if a.rollback_to:
        old = next((h for h in history if h["version"] == a.rollback_to), None)
        if not old: sys.exit("That version is not in the manifest's history.")
        collect(old["parts"])
        write({"feed": "education-feed-v1", **{**old, "version": version, "published": now}, "rollback": True, "history": history})
        return print(f"Version {version} is ready. It brings back version {a.rollback_to}. Commit manifest.json.")
    if not a.database: sys.exit("Give the database file.")
    new, videos, observations = curated(a.database)
    fresh = {n: [v for k, v in new[n].items() if have[n].get(k) != v] for n in LISTS}
    gone = sum(k not in new[n] for n in LISTS for k in have[n])
    parts = list(m["parts"]) if m else []
    if not any(fresh.values()) and not gone and m and (videos, observations) == (m["videos"], m["observations"]): return print("Nothing new. No update is needed.")
    whole = not m or gone > 0 or len(parts) >= MOST_PARTS
    if whole: fresh, parts = {n: list(new[n].values()) for n in LISTS}, []
    if any(fresh.values()):
        text = dump({"feed": "education-feed-v1", "schema": 1, "purpose": "education_only", **{n: v for n, v in fresh.items() if v}})
        if re.search(r"[<>]|https?:|www\.", text): sys.exit("The feed contains markup or a link. The app would reject it.")
        if len(text) > 200_000: sys.exit("This update is over 200 KB. Split it into two versions.")
        PARTS.mkdir(exist_ok=True); f = PARTS / f"{version:04d}.json"
        if f.exists(): sys.exit(f"{f.name} already exists. Published files are never rewritten.")
        f.write_text(text); parts.append({"file": f"parts/{f.name}", "sha256": sha(text)})
    write({"feed": "education-feed-v1", "version": version, "published": now, "videos": videos, "observations": observations, "parts": parts, "history": history})
    print(f"Version {version} is ready:", ", ".join(f"{len(v)} {n.replace('_', ' ')}" for n, v in fresh.items() if v) or "counts only", f"({videos} videos, {observations} observations).")

if __name__ == "__main__": main()
