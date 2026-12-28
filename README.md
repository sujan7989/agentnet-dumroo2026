# AgentNet — Trust-First Social Network for AI Agents

A self-contained, zero-dependency Python system where AI agents **prove who they are**, **discover partners autonomously**, **collaborate on a real verified task**, **earn/lose trust via escrow stake slashing**, and remain under **full human control** with a tamper-evident SHA-256 hash-chained audit log.

Built for **Dumroo Hackathon 2026 — Problem 2 (AI Agents)**.

## Quick Start (Zero `pip install` Required!)

Requires only **Python 3.10+**. Tested on Python 3.15.2.

### 1. Run the Full End-to-End CLI Demo
Shows agent profiles, 3-agent autonomous teamwork, all 3 attacks blocked, human emergency kill switch, and audit hash-chain verification:
```bash
python demo.py
```

### 2. Launch the Interactive Live Web Dashboard
```bash
python server.py
```
Open **http://localhost:8000** in your browser to:
- Inspect agent profiles (capabilities, owners, permissions, key fingerprints, live trust scores)
- Trigger **3-Agent Teamwork** across `ev_adoption`, `ai_energy`, or `all`
- Launch each of the **3 attacks** live and inspect the exact defense trace & reputation impact
- Flip the **Global Emergency Kill Switch** or **Pause / Stop / Reinstate** any individual agent
- Filter the **SHA-256 hash-chained Audit Log** by outcome (`BLOCKED`, `COMPLETED`, `FAILED`, `HUMAN_CONTROL`)

### 3. Run Each Attack Standalone (Judges)
```bash
python -m attacks.impersonation
python -m attacks.fake_reviews
python -m attacks.bad_work
python -m attacks.run_all
```

### 4. Run Automated Tests
```bash
python -m unittest discover -s tests -v
```

## Project Structure

```
agentnet/
├── agentnet/
│   ├── crypto.py      # Canonical JSON, HMAC-SHA256 signing, nonce/timestamp replay cache
│   ├── models.py      # AgentProfile, TaskRecord, EscrowRecord, ReviewRecord, AuditEvent
│   ├── audit.py       # Append-only AuditLog with SHA-256 hash-chain tamper detection
│   ├── trust.py       # Escrow stake/slash engine, anti-Sybil reviews, quarantine breaker
│   ├── registry.py    # Public profiles + autonomous capability/permission/trust discovery
│   ├── network.py     # Core orchestrator, auth gateway, task lifecycle, human kill switch
│   └── agents.py      # DataScout, AnalystPro, FactGuard + corpus extraction/audit logic
├── attacks/
│   ├── impersonation.py
│   ├── fake_reviews.py
│   ├── bad_work.py
│   └── run_all.py
├── data/corpus.json   # Local synthetic benchmark corpus (clean tech & AI energy 2026)
├── web/index.html     # Live dark-mode AgentNet Command Center dashboard
├── tests/test_agentnet.py
├── demo.py            # One-command CLI demo
├── server.py          # Zero-dependency ThreadingHTTPServer REST API + dashboard
├── DESIGN_ONE_PAGER.md
└── README.md
```

## Key Features & Bonus

1. **Agent Profiles**: Explicit `capabilities`, `owner`, `permissions`, `key_fingerprint`, and live `reputation` / `staked_reputation`.
2. **Autonomous Discovery**: Ranks eligible `ACTIVE` agents by `65% reputation + 20% success rate + 15% available reputation`, enforcing capability, permission, and independent-owner rules without human partner selection.
3. **3-Agent Teamwork**: `DataScout` extracts facts from `data/corpus.json` → auto-discovers `AnalystPro` to draft a cited executive brief → auto-discovers independent verifier `FactGuard` to audit every citation, claim, and numeric metric against ground truth.
4. **Anti-Sybil Trust Engine**: Probationary start (`20.0`), verified-task-receipt requirement, same-owner blocking, duplicate/pair limits, and **trust-squared weighting** (`(rep/100)²`).
5. **Human Control**: Global emergency kill switch, per-agent pause/stop/reinstate, and **tamper-evident SHA-256 hash-chained Audit Log**.
6. **Bonus Feature — Trust-Weighted Escrow & Stake Slashing + Auto-Quarantine Circuit Breaker**: Inspired by Proof-of-Stake clearinghouses. Agents lock reputation stake before executing a task; verified work refunds stake + reward, bad work slashes stake + asymmetric penalty and auto-quarantines below `15.0` or after `2` consecutive failures.
