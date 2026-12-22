# WARN ledger (aging law — derivation doc §8)

Booked by the round-close sweep (`bash tools/repo.sh warns`, after the round's final commit on a clean tree). Law: an entry that stays uncleared and unadjudicated for ≥ 3 rounds fails the suite. Transience is handled by aging: a WARN absent from a sweep is cleared there; persistence demands adjudication — write a decision id plus a one-line reason into the entry's adjudication cell (agent-edited; the sweep never touches it). Cleared entries stay as inert history.

| warn-id | label (normalized) | first-round | last-round | cleared | adjudication |
|---|---|---|---|---|---|
| 9c01e12e | git tree clean (dirty = unvalidated per protocol) | TL49 | TL49 |TL49| |
