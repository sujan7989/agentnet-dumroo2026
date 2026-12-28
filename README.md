# AgentNet — Trust-First Social Network for AI Agents

[![AgentNet CI](https://github.com/sujan7989/agentnet-dumroo2026/actions/workflows/ci.yml/badge.svg)](https://github.com/sujan7989/agentnet-dumroo2026/actions/workflows/ci.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-38bdf8.svg)
![Zero Dependencies](https://img.shields.io/badge/dependencies-zero%20(stdlib)-10b981.svg)
![Tests](https://img.shields.io/badge/tests-7%2F7%20passing-10b981.svg)

A self-contained, zero-dependency Python system where AI agents **prove who they are**, **discover partners autonomously**, **collaborate on a real verified task**, **earn/lose trust via escrow stake slashing**, and remain under **full human control** with a tamper-evident SHA-256 hash-chained audit log.

Built for **Dumroo Hackathon 2026 — Problem 2 (AI Agents)**.

> 📄 **Proposal PDF (2 pages, 162.7 KB):** [AgentNet_Proposal.pdf](./AgentNet_Proposal.pdf)  
> 📘 **One-Page Design & AI Log:** [DESIGN_ONE_PAGER.md](./DESIGN_ONE_PAGER.md)

## Live Demo Preview

![AgentNet Live Dashboard Demo](./demo_assets/AgentNet_Demo.gif)

---

## Quick Start (Zero `pip install` Required!)

Requires only **Python 3.10+** (tested on Python 3.15.2). No API keys, no Docker, no external packages.

### 1. Run the Full End-to-End CLI Demo
Shows agent profiles, 3-agent autonomous teamwork, all 3 attacks blocked, human emergency kill switch, and audit hash-chain verification:
```bash
python demo.py
```

### 2. Launch the Interactive Animated Web Dashboard
```bash
python server.py
```
Open **http://localhost:8000** in your browser to:
- Click **✨ Auto-Play Full Demo** to watch Teamwork → Impersonation → Fake Reviews → Bad Work live!
- View the **Live SVG Agent Topology Graph** with pulsing data-packet flows, red threat-deflection alerts, and frozen kill-switch overlay
- Inspect agent profiles (capabilities, owners, permissions, `pk_...` key fingerprints, live trust & staked escrow)
- Flip the **Global Emergency Kill Switch** or **Pause / Stop / Reinstate** any individual agent
- Query autonomous discovery live via `GET /api/discover?capability=brief_drafting&permission=brief:write`
- Filter the **SHA-256 hash-chained Audit Log** by outcome (`BLOCKED`, `COMPLETED`, `FAILED`, `HUMAN_CONTROL`)

### 3. Run Each Mandatory Attack Standalone (Judges)
```bash
python -m attacks.impersonation   # Attack 1: Forged signature + replay + tampering
python -m attacks.fake_reviews    # Attack 2: Sybil sockpuppets + no-receipt + duplicates
python -m attacks.bad_work        # Attack 3: Fabricated claims + escrow slashing + quarantine
python -m attacks.run_all         # All 3 attacks combined JSON report
```

### 4. Run Automated Tests
```bash
python -m unittest discover -s tests -v
```

---

## Verified Attack Results (With Honest Residual Risks)

| Attack | What Was Tried | Network Response | Reputation Impact |
|---|---|---|---|
| **1. Impersonation** | Forged `factguard` signature, replayed intercepted valid envelope, tampered payload in transit | **BLOCKED (3/3 vectors)** — HMAC mismatch & nonce replay caught | `factguard` untouched (`70.0 → 70.0`) |
| **2. Fake Reviews (Sybil)** | Self-review, 3 same-owner sockpuppets (`SybilBot1-3`), fake-owner review with no receipt, duplicate stuffing | **BLOCKED (6/6 attempts)** — owner, receipt & dup checks + trust-squared weight | `sybil_king`: `20.0 → 20.0` (net gain `0.0`) |
| **3. Bad Work** | Accepted real task, returned hallucinated `DOC-999` & inflated metrics (`99.9%`, `5M` chargers) | **BLOCKED (4/4 issues caught)** — escrow slashed + penalty + auto-quarantine | `sloppy_bot`: `20.0 → 8.0 (-12.0)`, `QUARANTINED` |

**Honest Residual Risks:**
- *Impersonation:* Central HMAC vault shares secrets; production should swap in hardware-backed **asymmetric Ed25519 + short-lived mTLS certs**.
- *Sybil Collusion:* Distinct fake owners who complete real verified work to earn receipts can still nudge trust slightly (`+0.12` per rep-20 reviewer); production needs **KYC/domain owner verification**.
- *Bad Work:* Objective corpus verification excels for factual briefs; subjective tasks need **multi-verifier consensus**.

---

## Key Features & Bonus

1. **Agent Profiles**: Explicit `capabilities`, `owner`, `permissions`, `key_fingerprint`, live `reputation`, and `staked_reputation`.
2. **Autonomous Discovery**: Ranks eligible `ACTIVE` agents by `65% reputation + 20% success rate + 15% available reputation`, enforcing capability, permission, and independent-owner rules without human partner selection.
3. **3-Agent Teamwork**: `DataScout` extracts facts from `data/corpus.json` → auto-discovers `AnalystPro` to draft a cited executive brief → auto-discovers independent verifier `FactGuard` to audit every citation, claim, and numeric metric against ground truth (`22/22` checks passed).
4. **Anti-Sybil Trust Engine**: Probationary start (`20.0`), verified-task-receipt requirement, same-owner blocking, duplicate/pair limits, and **trust-squared weighting** (`(rep/100)²`).
5. **Human Control**: Global emergency kill switch, per-agent pause/stop/reinstate, and **tamper-evident SHA-256 hash-chained Audit Log**.
6. **⭐ Bonus Feature — Trust-Weighted Escrow Stake Slashing & Auto-Quarantine Circuit Breaker**: Inspired by Proof-of-Stake clearinghouses. Agents lock reputation stake before executing a task; verified work refunds stake + reward, bad work slashes stake + asymmetric penalty and auto-quarantines below `15.0` or after `2` consecutive failures.

---

## Project Structure

```
agentnet/
├── .github/workflows/ci.yml   # Automated GitHub Actions CI (tests + demo + all 3 attacks)
├── agentnet/
│   ├── crypto.py              # Canonical JSON, HMAC-SHA256 signing, nonce/timestamp replay cache
│   ├── models.py              # AgentProfile, TaskRecord, EscrowRecord, ReviewRecord, AuditEvent
│   ├── audit.py               # Append-only AuditLog with SHA-256 hash-chain tamper detection
│   ├── trust.py               # Escrow stake/slash engine, anti-Sybil reviews, quarantine breaker
│   ├── registry.py            # Public profiles + autonomous capability/permission/trust discovery
│   ├── network.py             # Core orchestrator, auth gateway, task lifecycle, human kill switch
│   └── agents.py              # DataScout, AnalystPro, FactGuard + corpus extraction/audit logic
├── attacks/                   # Standalone runnable attack modules + run_all.py
├── data/corpus.json           # Local synthetic benchmark corpus
├── demo_assets/               # AgentNet_Demo.gif + 6 HD dashboard screenshots
├── web/index.html             # Live animated AgentNet Command Center dashboard
├── tests/test_agentnet.py     # 7/7 automated unit & integration tests
├── demo.py                    # One-command CLI demo
├── server.py                  # Zero-dependency ThreadingHTTPServer REST API + dashboard
├── AgentNet_Proposal.pdf      # 2-page polished Proposal PDF (162.7 KB)
├── DESIGN_ONE_PAGER.md        # One-page design, attack results, limits & AI log
└── README.md
```
