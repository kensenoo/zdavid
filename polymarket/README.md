# Polymarket Quant OS

> A research-first, risk-gated system for discovering, validating, simulating, and—only when explicitly enabled—executing prediction-market strategies.

## Evolution archive

The complete design history is preserved from V1.0 through V4.0. Read [PROJECT_HISTORY.md](PROJECT_HISTORY.md) for the narrative, [EVOLUTION_MAP.md](EVOLUTION_MAP.md) for the capability map, and `evolution/` for individual release records.

## Status

**Architecture and delivery plan only.** No live trading code or credentials are included. The intended sequence is `research → backtest → paper → shadow → limited live → production`.

## V1.0 implementation

The first read-only market explorer is implemented with Python's standard library. It calls Polymarket's public Gamma `markets` endpoint and never submits orders or reads wallet credentials.

```powershell
python -m pip install -e .
polymarket-explorer --limit 10
```

The V1.1 scanner can rank and filter only on observable market metrics:

```powershell
polymarket-explorer --limit 50 --sort-by liquidity --min-volume 100000 --min-liquidity 10000
```

To build a local, read-only observation history, record a snapshot periodically. `--show-changes` compares the current results with the preceding local snapshot, then records the current observation. A price change is descriptive only—not a trade instruction.

```powershell
polymarket-explorer --limit 50 --record-snapshot
polymarket-explorer --limit 50 --show-changes --min-change 0.02
```

Run its tests with:

```powershell
$env:PYTHONPATH = "src"
python -m unittest discover -s tests -v
```

## Non-negotiable release gates

- Calibrated probabilities and logged evidence precede sizing.
- Out-of-sample and walk-forward evidence precede paper trading.
- Paper and shadow modes precede any live order capability.
- Risk controls can veto every other component.
- Live execution requires separate, explicit human authorization and isolated credentials.

## Current implementation milestones

- **V1.0:** public, read-only market explorer.
- **V1.1:** observable volume/liquidity scanning and filtering.
- **V1.2 / V1.5:** SQLite market snapshots and descriptive price-change observation.
- **V1.3:** local-only simulated cash ledger, available as a library module.
- **V1.4:** research-only probability-gap strategy contract; no order or sizing methods exist.
- **V1.7:** reusable paper-trading risk gate with hard per-order and aggregate-exposure limits.
- **V1.6:** reproducible local-snapshot replay with explicitly mark-to-market-only metrics.
- **V1.8:** named multi-strategy registry that combines research candidates while keeping execution separate.
- **V1.9:** a read-only research framework joining market data, scanning, and multi-strategy evaluation into one auditable run.
- **V2.0:** fair-probability estimates, calibration diagnostics, and append-only local audit events for Alpha research.
- **V2.7 / V2.9:** explicit strategy lifecycle and portfolio-level paper exposure controls.
- **V3.4:** Shadow decisions that can be compared with outcomes but never execute.

## Product safety boundary

The available runtime modes are `research`, `paper`, and `shadow`. `live` is intentionally rejected by the product and has no configuration, credential, order-routing, or activation path. This makes the delivered system a research, simulation, and shadow-observation product—not an autonomous real-money trading bot.

Run a local-history replay after at least two snapshots have been recorded:

```powershell
polymarket-backtest MARKET_ID Yes --stake 100
```

This experiment deliberately excludes fees, spread, slippage, fill modelling, and settlement. It is research evidence, not a performance claim.

Paper orders are local SQLite records only and must pass hard risk limits before they are stored. The explicit confirmation flag prevents accidental writes:

```powershell
polymarket-paper MARKET_ID Yes --shares 10 --price 0.40 --max-order-cost 10 --max-total-cost 100 --confirm-paper-order
```

This command cannot submit any external order.

## Disclaimer

This project is engineering and research documentation, not investment advice or a promise of profitability. Confirm platform terms and applicable law before any deployment.
