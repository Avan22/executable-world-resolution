# Generic SPX CSV Template

## Required fields
- `quote_date` or a filename date
- `underlying_symbol` with `^SPX` or `SPX`
- Either `root` or `contract_symbol` / `option_symbol`
- `expiration`, `strike`, `option_type`
- `bid`, `ask`

## Strongly preferred fields
- `quote_datetime` for exact close/intraday alignment
- `volume`, `open_interest`
- `underlying_bid` and `underlying_ask`, or `active_underlying_price`

## Forward-anchor rule
- A run is admissible only if each snapshot has futures, underlying bid/ask, active underlying price, or matched call-put pairs for parity anchoring.

## Expected operator
- `ewr run-free-spx-generic-csv --artifact-root <root> --study-id <id> --source <csv1> <csv2> ... --source-label market_chameleon`

## Notes
- The parser accepts alternate column names such as `contractsymbol`, `contract_symbol`, `symbol`, `option_symbol`, `oi`, `trade_volume`, `last_price`, `mark`, and `spot`.
- The template rows are examples only and must be replaced with real exports.
