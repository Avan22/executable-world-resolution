# LEAN Filter Audit

## Thresholds
- `min_open_interest_for_shorts` = `500`
- `min_daily_volume_for_shorts` = `50`
- `max_mid_width_pct_atm` = `0.15`
- `max_mid_width_pct_wings` = `0.25`
- `allow_long_only_wings` = `True`
- `max_snapshot_deviation_seconds` = `180`
- `hard_dte_window` = `None`

## Snapshot summaries
### 2021-01-04
- raw quotes: `17`
- long eligible: `12`
- short eligible: `2`
- final menu: `12`
- fit status: `SUCCESS` | under_resolved=`False`
- quality flags: `{"insufficient_open_interest_for_shorts": 13, "insufficient_volume_for_shorts": 14, "stale_quote": 1, "width_rejected": 4}`

### 2021-01-14
- raw quotes: `4`
- long eligible: `4`
- short eligible: `0`
- final menu: `4`
- fit status: `UNDER_RESOLVED` | under_resolved=`True`
- quality flags: `{"insufficient_open_interest_for_shorts": 1, "insufficient_volume_for_shorts": 4}`

### 2023-06-26
- raw quotes: `4`
- long eligible: `3`
- short eligible: `0`
- final menu: `3`
- fit status: `SUCCESS` | under_resolved=`False`
- quality flags: `{"insufficient_open_interest_for_shorts": 4, "insufficient_volume_for_shorts": 4, "width_rejected": 1}`

## Archive details
- `/Users/avan22/projects/lean-runtime/Data/indexoption/usa/minute/spx/20210104_quote_european.zip` -> snapshot `2021-01-04` members `6` regex `6` selector rows `5` invalid selected `0` emitted `5`
- `/Users/avan22/projects/lean-runtime/Data/indexoption/usa/minute/spx/20210114_quote_european.zip` -> snapshot `2021-01-14` members `6` regex `6` selector rows `4` invalid selected `0` emitted `4`
- `/Users/avan22/projects/lean-runtime/Data/indexoption/usa/minute/spxw/20210104_quote_european.zip` -> snapshot `2021-01-04` members `12` regex `12` selector rows `12` invalid selected `0` emitted `12`
- `/Users/avan22/projects/lean-runtime/Data/indexoption/usa/minute/spxw/20230626_quote_european.zip` -> snapshot `2023-06-26` members `4` regex `4` selector rows `4` invalid selected `0` emitted `4`
