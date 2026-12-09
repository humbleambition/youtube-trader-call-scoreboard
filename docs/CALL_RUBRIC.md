# Trust labels for short-term calls

Every call whose short-term bias is scored (bullish, bearish or neutral) gets one trust label. The label asks one
question: *would a fair listener agree the speaker committed to this direction for the next session or so?*
Only **clear** calls go into the clear-only leaderboard. The all-calls leaderboard is unchanged.

| label | meaning |
|---|---|
| `clear` | One instrument, one direction, said as the speaker's own expectation for the next session to about a week. Not hedged both ways. |
| `vague` | Hedged ("could", "might", "either way"), both scenarios given with no preference, no time frame or a longer one, a condition with no price level ("if the Fed is dovish"), or a direction the extractor inferred rather than heard. |
| `unverifiable` | The quote and transcript don't show what was meant, the instrument looks misheard, or it isn't a forecast at all (a recap of what already happened, a teaching example, a position report with no view). |

## Conditional calls

"If 6,800 breaks we go to 6,700" is `clear` **with a trigger** (`level` 6800, `side` below). The scorer counts it
only when the trigger was reached during the scored session (that session's low at or below the level, or
high at or above it, scaled to the quoted instrument). An untriggered conditional call is left out, the same as
a vague one. Conditions with no price level are `vague`.

## Examples

clear
- "I think we get a push lower tomorrow, I'm looking for 6,650 on the S&P." (no trigger)
- "Gold should keep running this week, I'm long and I expect higher." (no trigger)
- "If we lose 24,000 on NQ, that opens 23,600." (trigger 24000, below)

vague
- "We could see a pullback here, or we could squeeze higher, we'll see."
- "Longer term I love silver." (no short-term horizon)
- "If CPI comes in hot, the market might sell off."

unverifiable
- "Tesla was up 4% today on the robotaxi news." (recap, no forecast)
- "Say you bought at 100 and it goes to 110…" (teaching example)
- "I added to my Nvidia position." (position report, no view stated)

## How labels were made

- Month 1 (Sep 24 to Oct 23, 2026): a separate labeling pass read each call's stored quote, condition and
  reason, and the transcript around its timestamp.
- Month 2 (Oct 24 to Nov 23, 2026): the extractor labeled each call while reading the full transcript, using
  this rubric.
- A sample of month 2 videos was also labeled by the month 1 process, to check the two agree (see
  docs/METHODOLOGY.md).
- Labels are model judgments. Dispute any label with the dispute_call issue template.
