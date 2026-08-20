# Yahoo Cache Audit

- cache id: `yahoo-live-spx-daily`
- study candidate ready: `False`

## Thresholds
- `min_open_interest_for_shorts` = `500`
- `min_daily_volume_for_shorts` = `50`
- `max_mid_width_pct_atm` = `0.15`
- `max_mid_width_pct_wings` = `0.25`
- `allow_long_only_wings` = `True`
- `max_snapshot_deviation_seconds` = `180`
- `hard_dte_window` = `None`

## Snapshot summaries
### 2026-04-23
- raw quotes: `19145`
- long eligible: `16973`
- short eligible: `1153`
- menu instruments: `16973`
- quality flags: `{"insufficient_open_interest_for_shorts": 15074, "insufficient_volume_for_shorts": 15853, "non_positive_bid": 903, "width_rejected": 2172}`

