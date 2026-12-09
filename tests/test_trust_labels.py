from ytscore.schema import Call, Trigger, VideoCalls
from ytscore.score import clear_only, trigger_hit


def test_old_calls_load_without_labels():
    c = Call(group="stocks", ticker="nvda")
    assert c.clarity is None and c.trigger is None


def test_label_fields_parse():
    c = Call(group="indices_futures", ticker="ES", clarity="clear", trigger={"level": 6800, "side": "below"})
    assert c.trigger.level == 6800 and c.trigger.side == "below"


def test_trigger_scaled_from_quoted_units():
    t = Trigger(level=680, side="below")          # SPY units, ES ref ~6800
    assert trigger_hit(t, ref=6850, pac=685, hi=6900, lo=6790) is True
    assert trigger_hit(t, ref=6850, pac=685, hi=6900, lo=6820) is False


def test_trigger_unplaceable_returns_none():
    assert trigger_hit(Trigger(level=10, side="above"), ref=6850, pac=None, hi=6900, lo=6800) is None


def test_clear_only_filters():
    rows = [dict(clarity="clear", next_day_ok=True, week_ok=True),
            dict(clarity="vague", next_day_ok=True, week_ok=False),
            dict(clarity="clear", trigger={"level": 1, "side": "above"}, trigger_hit=False, next_day_ok=False, week_ok=None),
            dict(clarity="clear", trigger={"level": 1, "side": "above"}, trigger_hit=True, next_day_ok=False, week_ok=True),
            dict(clarity=None, next_day_ok=True)]
    out = clear_only(rows)
    assert [r["next_day_ok"] for r in out] == [True, None, None, False, None]
    assert rows[1]["next_day_ok"] is True      # input untouched


def test_estimated_dates_are_not_scored():
    from ytscore.score import score_call
    v = VideoCalls(video_id="x", channel="c", video_date="2026-11-02", date_source="estimated",
                   calls=[{"group": "stocks", "ticker": "NVDA", "short_term": {"bias": "bullish"}}])
    rows = [["2026-10-30", 1, 1, 1, 100.0, 1], ["2026-11-02", 1, 1, 1, 101.0, 1], ["2026-11-03", 1, 1, 1, 102.0, 1]]
    rec, _ = score_call(v, v.calls[0], rows)
    assert "next_day_ok" not in rec and rec["date_source"] == "estimated"


def test_pre_split_quote_is_kept():
    from ytscore.score import score_call
    v = VideoCalls(video_id="x", channel="c", video_date="2026-11-02",
                   calls=[{"group": "stocks", "ticker": "SNDK", "price_at_call": 800, "short_term": {"bias": "bullish"}}])
    rows = [["2026-10-30", 1, 1, 1, 100.0], ["2026-11-02", 1, 1, 1, 110.0], ["2026-11-03", 1, 1, 1, 112.0]]
    rec, bad = score_call(v, v.calls[0], rows)
    assert bad is None
