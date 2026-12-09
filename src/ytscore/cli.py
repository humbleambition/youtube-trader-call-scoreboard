"""Command line: ytscore ingest | extract | score | leaderboard | chart | twins | agree"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__


def _load_env(path: str = ".env"):
    import os
    p = Path(path)
    if p.exists():
        for line in p.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def _scored(a) -> list[dict]:
    scored = json.loads(Path(a.scored).read_text())
    if getattr(a, "clear_only", False):
        from .score import clear_only
        scored = clear_only(scored)
    return scored


def cmd_ingest(a):
    from .config import load_channels
    from .ingest import ingest, list_channel_videos
    ids = list(a.video_ids)
    if a.channels:
        for ch in load_channels(a.channels):
            if a.only and ch["name"] not in a.only:
                continue
            vids = list_channel_videos(ch, max_days=a.days)
            ids += [v["id"] for v in vids if v["id"]]
            if a.list_out:
                Path(a.list_out).parent.mkdir(parents=True, exist_ok=True)
                with open(a.list_out, "a") as f:
                    for v in vids:
                        f.write(json.dumps(v, ensure_ascii=False) + "\n")
    st = ingest(dict.fromkeys(ids), a.out, force=a.force)
    for k, v in st.items():
        print(k, v)


def cmd_extract(a):
    from .extract import extract_file
    _load_env()
    meta = dict(video_id=a.video_id or Path(a.transcript).stem, channel=a.channel, title=a.title or "",
                approx_date=a.date)
    print(extract_file(a.transcript, meta, a.out))


def cmd_score(a):
    from .config import load_exclusions
    from .score import run
    out, dropped = run(a.calls, load_exclusions(a.exclusions), a.prices, a.out, asof=a.asof, refresh=a.refresh)
    n1 = sum(x.get("next_day_ok") is not None for x in out)
    nw = sum(x.get("week_ok") is not None for x in out)
    print(f"{len(out)} calls scored -> {a.out}  (next-session scored: {n1}, 1-week scored: {nw})")
    if dropped:
        print("dropped for price mismatch (channel, ticker, quoted, ref close):")
        for d in dropped:
            print("  ", d)


def cmd_leaderboard(a):
    from .leaderboard import build, to_markdown
    rows = build(_scored(a), a.since, a.until, a.min_n)
    if a.json:
        Path(a.json).write_text(json.dumps(rows, indent=1))
    print(to_markdown(rows))


def cmd_chart(a):
    from .leaderboard import build
    from .viz import leaderboard_chart, session_heatmap
    scored = json.loads(Path(a.scored).read_text())
    Path(a.out).mkdir(parents=True, exist_ok=True)
    sess, _ = session_heatmap(scored, Path(a.out) / "session_heatmap.png", min_channel_calls=a.min_n)
    rows = build(scored, min_n=a.min_n)
    dates = sorted(x["date"] for x in scored)
    leaderboard_chart(rows, Path(a.out) / "leaderboard.png", window=f"calls made {dates[0]} to {dates[-1]}")
    print("wrote", Path(a.out) / "session_heatmap.png", Path(a.out) / "leaderboard.png")
    from .viz import calls_heatmap
    for d in (a.session or []):
        print("wrote", calls_heatmap(scored, d, Path(a.out) / f"calls_short_{d}.png"))
    for d in (a.week or []):
        print("wrote", calls_heatmap(scored, d, Path(a.out) / f"calls_week_{d}.png", horizon="week"))


def cmd_twins(a):
    from .leaderboard import build
    from .prices import fetch, load
    from .twins import pool_start, twin_test
    from .score import yahoo_symbol
    scored = _scored(a)
    rows = build(scored, a.since, a.until, a.min_n)
    scored = [r for r in scored if a.since <= r["date"] <= a.until]
    chans = [r["channel"] for r in rows]
    if a.fetch:
        syms = {yahoo_symbol(r["ticker"], r["group"]) for r in scored
                if r.get("next_day_ok") is not None and r["channel"].strip() in chans}
        fetch(sorted(syms), a.prices, pool_start(a.until), a.until)
    res = twin_test(scored, lambda s: load(s, a.prices, a.until), chans, a.until, n_sets=a.sets)
    Path(a.out).write_text(json.dumps(res, indent=1))
    print("| Channel | Hit rate | Random-day twins | Twin p | Holm-adjusted p |\n|---|---|---|---|---|")
    for r in rows:
        t = res[r["channel"]]
        print(f"| {r['channel']} | {100 * t['hit']:.0f}% | {100 * t['twin_mean']:.0f}% | {t['twin_p']:.4f} | "
              f"{t['twin_p_holm']:.3f} |")


def cmd_agree(a):
    from .agree import compare
    res = compare(a.a, a.b)
    if a.out:
        Path(a.out).write_text(json.dumps(res, indent=1))
    print({k: v for k, v in res.items() if k != "per_video"})


def main(argv=None):
    p = argparse.ArgumentParser(prog="ytscore", description=__doc__)
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("ingest", help="fetch captions into a local, git-ignored transcripts/ folder")
    s.add_argument("video_ids", nargs="*")
    s.add_argument("--channels", help="channels.yaml: list each channel's recent videos and ingest them")
    s.add_argument("--only", nargs="*", help="limit --channels to these channel names")
    s.add_argument("--days", type=int, default=2, help="with --channels: videos from the last N days")
    s.add_argument("--list-out", help="append the video listing (JSON lines) here")
    s.add_argument("--out", default="transcripts")
    s.add_argument("--force", action="store_true")
    s.set_defaults(func=cmd_ingest)

    s = sub.add_parser("extract", help="extract calls from one transcript with an LLM")
    s.add_argument("transcript")
    s.add_argument("--channel", required=True)
    s.add_argument("--date", required=True, help="listing date YYYY-MM-DD (the host's stated date wins)")
    s.add_argument("--title")
    s.add_argument("--video-id")
    s.add_argument("--out", default="data/calls")
    s.set_defaults(func=cmd_extract)

    s = sub.add_parser("score", help="score calls against Yahoo daily closes")
    s.add_argument("--calls", default="data/calls")
    s.add_argument("--exclusions", default="exclusions.yaml")
    s.add_argument("--prices", default=".cache/prices", help="price cache directory")
    s.add_argument("--asof", help="use only bars before this date (YYYY-MM-DD) for a reproducible snapshot")
    s.add_argument("--refresh", action="store_true", help="re-download prices even if cached")
    s.add_argument("--out", default="data/scored_calls.json")
    s.set_defaults(func=cmd_score)

    s = sub.add_parser("leaderboard", help="print the per-channel leaderboard (markdown)")
    s.add_argument("--scored", default="data/scored_calls.json")
    s.add_argument("--since", default="0000")
    s.add_argument("--until", default="9999")
    s.add_argument("--min-n", type=int, default=15)
    s.add_argument("--json", help="also write rows as JSON here")
    s.add_argument("--clear-only", action="store_true", help="count only calls labeled clear (docs/CALL_RUBRIC.md)")
    s.set_defaults(func=cmd_leaderboard)

    s = sub.add_parser("chart", help="session heatmap + leaderboard chart (PNG)")
    s.add_argument("--scored", default="data/scored_calls.json")
    s.add_argument("--min-n", type=int, default=15)
    s.add_argument("--out", default="out")
    s.add_argument("--session", nargs="*", help="YYYY-MM-DD sessions: per-call heatmap, next-session window")
    s.add_argument("--week", nargs="*", help="YYYY-MM-DD reference closes: per-call heatmap, one-week window")
    s.set_defaults(func=cmd_chart)

    s = sub.add_parser("twins", help="random-day twin test per ranked channel, Holm-corrected")
    s.add_argument("--scored", default="data/scored_calls.json")
    s.add_argument("--min-n", type=int, default=15)
    s.add_argument("--prices", default=".cache/prices_twin", help="price cache with ~6 months of history")
    s.add_argument("--fetch", action="store_true", help="download the history the twin pool needs first")
    s.add_argument("--until", default="2026-10-31", help="pool uses sessions before this date")
    s.add_argument("--sets", type=int, default=10_000)
    s.add_argument("--since", default="0000", help="only calls made on or after this date")
    s.add_argument("--clear-only", action="store_true", help="test only calls labeled clear")
    s.add_argument("--out", default="data/twins.json")
    s.set_defaults(func=cmd_twins)

    s = sub.add_parser("agree", help="agreement between two extraction passes over the same videos")
    s.add_argument("a", nargs="?", default="data/calls")
    s.add_argument("b", nargs="?", default="data/calls_check")
    s.add_argument("--out", default="data/agreement.json")
    s.set_defaults(func=cmd_agree)

    a = p.parse_args(argv)
    a.func(a)


if __name__ == "__main__":
    sys.exit(main())
