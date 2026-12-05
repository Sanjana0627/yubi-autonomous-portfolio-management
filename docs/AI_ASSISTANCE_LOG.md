# AI assistance audit log

Tool: ChatGPT (GPT-6.2). Used during problem selection, repository analysis, implementation stages 1–8, automated test generation, Docker configuration, dashboard and documentation. No runtime LLM dependency is used by the challenge engine. Candidate: add any other AI tools actually used.

## Recorded correction — Stage 3
As reported during Stage 3 development, an AI-generated test assumed that an aggressive client must always own equities. That was incorrect: permission to invest is not a requirement to invest, and the signal ranking may favor other eligible assets. The test was revised to supply favorable equity signals and verify eligibility instead of asserting an unconditional equity allocation. Stage 3 reported 32 passing tests. Review the actual test in `tests/challenge/test_agents.py` and be prepared to explain this distinction. The failed intermediate version was not retained in the supplied patch history, so this entry is based on the development conversation rather than a preserved failing commit.

## Additional development observations
- The upstream baseline contained configuration/interface mismatches and insufficient training windows. These were not silently marked fixed. The challenge runner tests its isolated implementation, not the entire upstream suite.
- Synthetic results were initially used; the candidate requested historical data. Stage 4B added an optional Yahoo Finance downloader and local replay, while retaining the deterministic offline evaluation.
- Historical returns are simulated and the comparator is unconstrained. The shock benchmark showed temporary market-driven breaches; these are reported rather than described as zero breaches throughout.

Candidate verification: review all generated code, test reports, actual tool usage and limitations before submission. Do not claim unperformed tests or fabricated results.
