# Autonomous Portfolio Management System

Yubi engineering challenge — simulated management of 50 independent client portfolios over two years. This is a simulation, not a live brokerage or investment advisory system.

## One-command evaluation

From the repository root, with Docker Desktop or Docker Engine running:

**Windows PowerShell:**

```powershell
powershell -ExecutionPolicy Bypass -File .\run-challenge.ps1
```

**Linux/macOS:** `make -f Makefile.challenge run`

The Docker image uses Python 3.12.6 (`python:3.12.6-slim-bookworm`) and the offline challenge has no third-party Python dependencies. The base image tag is version-pinned but not digest-pinned. A cold build requires access to the base image registry; evaluation itself does not require network access. The Windows runner writes results to the host `results/` folder and measures build plus execution. On Linux/macOS, to retain the results outside the container, run `mkdir -p results` and `docker run --rm --mount "type=bind,source=$(pwd)/results,target=/app/results" yubi-portfolio` after the build.

Local alternative with Python 3.12.6: `python run_challenge.py`. This runs the challenge test suite, a seeded 50-client two-year simulation, independent audit and financial metrics, then adversarial and market-stress benchmarks. Nonzero exit codes indicate failed checks. The default dataset is synthetic, not historical. The required three-minute cold-build target must be verified on the evaluation machine; the engine timings below exclude Docker builds.

## Project overview

The system autonomously monitors separate accounts, proposes risk-aware allocations, validates trades against individual policies, and independently audits executed transactions. It supports a configurable asset universe, historical replay, synthetic stress testing, and a browser-based reporting dashboard.

## Architecture and execution flow

```mermaid
flowchart TD
    A[Dated prices and client policies] --> B[Chronological simulation]
    B --> C[Market agent: prior closes only]
    C --> D[Allocation agent: eligibility and bounded weights]
    D --> E[Risk agent: sell-first sizing and preflight]
    E --> F[Execution gateway: lock, version, suitability, post-trade limits]
    F -->|Approved| G[Account state and receipt]
    F -->|Rejected| H[Unchanged account state]
    G --> I[Independent ledger replay and daily NAV checks]
    I --> J[JSON reports and offline HTML dashboard]
```

The market signal is 20-period momentum minus twice mean absolute daily return dispersion (up to 21 prior prices). Allocation ranks eligible instruments and applies client position, equity and cash limits with 200-basis-point buffers. The risk agent proposes integer-share adjustments, sells before buys and uses exact feasibility checks to reduce buy size. Accounts are marked and checked each session; scheduled rebalancing occurs every five sessions, with additional attempts on observed breaches. Current close is the assumed simulated fill price; signals exclude that close. There are no LLM calls at runtime.

Cash and prices use integer cents, limits use basis points, and fees are rounded upward at five basis points of absolute traded notional. Each execution engine maintains per-account locks, version checks, order-ID idempotency and immutable snapshots. The independent audit reconstructs cash, holdings, fees and NAV from receipts and checks static client policies without calling the execution validator. This is an in-memory, single-process design; it is not a durable or externally isolated security boundary.

## Inputs and historical evaluation

The optional downloader uses Yahoo Finance through `yfinance`. Install the optional downloader in a separate environment (`python -m pip install yfinance`); its dependencies are not part of the offline evaluation lock. Record the exact installed downloader version in the generated provenance file; do not treat this optional network workflow as a reproducible container build.

```powershell
python -m src.challenge.download_market
python -m src.challenge.main --assets data/historical/assets.json --market-data data/historical/market_prices.csv --count 50 --output results/historical
python -m src.challenge.main --assets data/historical/assets.json --market-data data/historical/market_prices.csv --count 500 --output results/historical_stress
```

The default historical universe is BND, SHY, TLT, HYG, GLD, SPY, QQQ, VTI, VXUS and VNQ. Dates requested: 2023-01-01 inclusive to 2025-01-01 exclusive. Adjusted closes are rounded to cents and used as a total-return proxy, not literal historical execution prices. Risk scores are illustrative. No forward filling is used. Check data rights before redistribution; keep downloaded vendor data local unless permission is established.

Custom evaluation accepts `--assets`, `--market-data`, `--clients`, `--count`, `--seed` and `--output` (custom client files override count). Asset JSON is a list of objects with `symbol`, `asset_class` (`equity`, `bond`, `other`) and integer `risk` (1–5). Price CSV is wide: `date` (ISO date), one integer-cent column per symbol, strictly increasing dates and positive prices. Supply the desired evaluation horizon in the CSV; custom data is not forced to two years. Example client JSON:

```json
[{"client_id":"C1","initial_cash_cents":10000000,"max_equity_bps":3000,"max_position_bps":2500,"min_cash_bps":1000,"max_asset_risk":2,"allowed_assets":["SHY","BND"],"objective":"income"}]
```

Example custom execution: `python -m src.challenge.main --assets assets.json --market-data prices.csv --clients clients.json --output results/custom`. Policies are data-driven; objective labels are descriptive, and numeric restrictions drive allocation. To run a different offline workload: `python -m src.challenge.main --seed 123 --count 500 --output results/custom_stress`.

## Tests and reports

```powershell
python -m unittest discover -s tests/challenge -v
python -m src.challenge.benchmark
python -m src.challenge.dashboard --report results/historical/simulation_report.json --label "50-client historical simulation" --output results/dashboard.html
```

Open the HTML in a browser. For an offline dashboard, use `results/challenge/simulation_report.json` instead. Reports include daily account NAV and issue observations, audit failures, aggregate financial metrics, gateway latency percentiles and stress outcomes. The dashboard is a report viewer, not a trading interface.

### Measured benchmark results (Windows 11, Python 3.12.6, AMD64)

| Workload | Result |
|---|---|
| Historical, 500 clients, 502 sessions | 251,000 account-days; 134,993 audited trades; zero unsuitable executed trades, audit failures or observed portfolio breaches |
| Simulation + audit/metrics, 500 clients | 11.672 + 1.921 = 13.593 seconds (excludes download, startup and build) |
| Historical aggregate performance | 14.079% total return; 6.832% CAGR; 4.925% annualized volatility; Sharpe 1.3674; drawdown −3.935% |
| Passive comparator | 31.794% unconstrained equal-weight buy-and-hold return; not a matched-risk benchmark |
| Adversarial gateway, 10,000 attempts | 1,421 approved; 8,579 rejected; zero unexpected outcomes; 65,972 requests/s; P50/P95/P99 7.1/16.8/41.2 µs |
| Synthetic shock (50 clients) | 30 pre-rebalance breach observations, zero unresolved, zero unsuitable executions or audit failures |

Metrics use aggregate NAV, 252 annualization sessions, zero risk-free rate and no external cash flows. Trade turnover is high; fees are included, but explicit bid/ask spreads, market impact, partial fills and taxes are not. The historical benchmark underperforms its unconstrained comparator. Results are scenario-specific, not proof of universal financial or regulatory compliance.

## Repository layout and scope

- `src/challenge/` — challenge implementation; `tests/challenge/` — focused tests.
- `Dockerfile`, `requirements-challenge.lock`, `run_challenge.py`, `run-challenge.ps1`, `Makefile.challenge` — isolated offline evaluation.
- `SUBMISSION.md` — required technical report; `docs/AI_ASSISTANCE_LOG.md` — audit trail; `THIRD_PARTY_NOTICES.md` — attribution.
- The standalone evaluation runs the challenge-specific modules and tests only. Development began in an open-source research repository; the standalone package excludes its legacy research modules and Git history. See `docs/AI_ASSISTANCE_LOG.md` for AI assistance.

## Limitations and safety

Only configured long-only policy rules are enforced; no universal legal/regulatory claim is made. Market price changes can create temporary exposure breaches; these are reported before and after attempted remediation. Severe simultaneous breaches may be infeasible to repair with individually compliant trades. Account state, receipts and locks are process-local, with no durable restart recovery or multi-process concurrency guarantees. At larger workloads, receipt and daily snapshot storage grows with trades and account-days; shared signals, streaming reports and partitioned durable ledgers are potential improvements. This is a prototype for simulated evaluation.
