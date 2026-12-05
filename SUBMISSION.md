# Problem 5 — Autonomous Portfolio Management System
Candidate Name: B Sanjana
Institution & Roll Identifier: VIT Chennai | 23BAI1129
GitHub Repository Link: https://github.com/Sanjana0627/yubi-autonomous-portfolio-management
Target Commit Hash: fe28b5cfae718405afed3952db53f2c3b703f30b
## 1. Problem Definition
Manage 50 separate client portfolios autonomously over two simulated years, respecting configurable investment suitability and portfolio limits. Demonstrate safety through independent transaction verification and stress testing, while maintaining meaningful trading activity and reproducible execution.

## 2. Solution Approach with use case
1. Load dated prices, instrument classifications and individual client policies.
2. Monitor every account each market session and generate risk-adjusted signals from prior observations.
3. Select eligible assets, calculate target weights and propose sell-first rebalancing trades.
4. Validate each proposed post-trade state against cash, holdings, exposure and suitability limits; reject invalid orders without state mutation.
5. Replay receipts independently and report portfolio performance, breach observations and audit failures.

Deterministic agents replace runtime LLM decisions for predictable latency and reproducibility. Synthetic data supports offline evaluation; separately downloaded historical data supports realistic price replay.

## 3. User Interface Design
An offline HTML dashboard reads generated JSON reports to display aggregate NAV, performance, compliance indicators, searchable client snapshots and adversarial benchmark results. CLI flags support custom input datasets and account counts.

## 4. System Architecture & Technical Approach
Python agents share dated price history and coordinate through an orchestrator. Signals rank assets by momentum minus twice mean absolute daily return dispersion, using up to 21 prior closes. Greedy bounded allocation applies eligibility, risk and basis-point limits, reserving buffers for fees and drift. The risk agent sizes integer shares and shrinks buys through binary search. NAV equals cash plus marked holdings. Integer-cent arithmetic and integer basis-point comparisons avoid floating-point accounting errors. Five-basis-point transaction fees round upward. The execution gateway commits immutable account snapshots and receipts under per-client locks. An independent audit reconstructs balances and verifies policy constraints without calling the gateway validator.

## 5. Invariants, Concurrency & Edge Conditions
Approved trades must preserve nonnegative cash and holdings, permitted assets, risk scores, cash floors, position and equity caps. Account versions reject stale orders; order identifiers provide per-account idempotency. Locks serialize same-account mutations within one execution engine. Tests cover invalid prices, unknown or restricted assets, insufficient cash, short sales, duplicates, concurrent requests and chronological replay. Market-driven breaches are distinct from executed violations; both are reported. The shock scenario observed 30 pre-rebalance breaches, all resolved. This is not proof that all arbitrary shocks are repairable.

## 6. Empirical Benchmarks & Performance Metrics
Candidate measurements: Windows 11 build 26200, Python 3.12.6, AMD64 Family 23 Model 104. Historical Yahoo Finance adjusted closes, ten ETFs, 502 sessions (2023-01-03–2024-12-31), static illustrative client policies, five-session scheduled rebalancing, five-basis-point fees. At 500 clients, 251,000 account-days and 134,993 trades were audited with zero unsuitable executions, audit failures or observed portfolio breaches. Simulation took 11.672s; audit/metrics 1.921s (13.593s combined, excluding download/build). Aggregate return 14.079%, CAGR 6.832%, Sharpe 1.3674 (zero risk-free), annualized volatility 4.925%, drawdown −3.935%. The unconstrained equal-weight comparator returned 31.794%. Gateway benchmark (seed 42, 10,000 attempts): 8,579 rejected, 1,421 approved, zero unexpected outcomes; 65,972 attempts/s; P50/P95/P99 7.1/16.8/41.2 microseconds. Container build and execution: [MEASURED SECONDS; COLD OR CACHED].

## 7. Trade-Off Analysis & Scalability Limits
Deterministic greedy allocation trades optimization sophistication for low latency. Buffers and client constraints reduce exposure but may sacrifice return; turnover remains high. At 10× accounts, receipt replay, per-account state and retained daily snapshots consume increasing CPU and memory. Proposed improvements include streaming audit logs, partitioned durable ledgers and vectorized valuation. Adjusted closes approximate total returns; no explicit spreads, market impact or taxes are modeled. In-memory locking does not guarantee crash recovery or multi-process safety. Offline dependencies are standard library only; the optional online downloader is separate. The base image is version-tagged, not digest-pinned.

## 8. AI Assistance Audit Log
ChatGPT (GPT-6.2) assisted architecture, code, tests and documentation. During Stage 3, an AI-written test incorrectly assumed an aggressive client must always hold equities. Eligibility does not imply allocation: signals can favor bonds. The test was corrected to supply favorable equity signals and verify policy eligibility; the Stage 3 suite then reported 32 passes. See `docs/AI_ASSISTANCE_LOG.md`. Development began using an open-source reference checkout; the standalone submission excludes its legacy modules. Provenance and applicable notices are retained separately. The candidate must verify this account and disclose any additional tools used.
