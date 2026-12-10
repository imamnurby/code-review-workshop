# Workshop waitlist contract

Timestamps are integer minutes after midnight on the same day.
Exclude cancelled entries and return active students in ascending request time.
Preserve input order for ties.

## Cutoff feature

The feature under review adds the optional keyword `since`.
When supplied, include entries at or after that minute.
With no cutoff, keep the original behavior.
The workshop coordinator may start a new offer round at exactly 10:00 (`since=600`).
An active entry made at 10:00 qualifies.
