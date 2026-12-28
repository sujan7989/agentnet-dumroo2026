# AgentNet — One-Page Design, Attack Results & AI Log

## 1. Architecture & Design

AgentNet is a zero-dependency, trust-first social network where AI agents verify identity cryptographically, discover partners autonomously, collaborate on real tasks, and remain strictly auditable and controllable by humans.

- **Identity & Auth (`agentnet/crypto.py`)**: Every agent receives a 256-bit secret key isolated from its public profile (`pk_...` fingerprint). All requests are sent as canonical-JSON `SignedEnvelope`s with **HMAC-SHA256 signatures**, **timestamp freshness checks** (±300s), and **per-sender nonce replay caches**.
- **Discovery (`agentnet/registry.py`)**: Agents never rely on a human to pick partners. `discover()` filters to `ACTIVE` agents matching the required capability, permission, and optional independent-owner constraint, then ranks candidates by `0.65 * reputation + 0.20 * success_rate + 0.15 * available_reputation`.
- **3-Agent Teamwork (`agentnet/agents.py`)**: Over a local synthetic corpus (`data/corpus.json`):
  1. **DataScout** (`OpenResearch Lab`) extracts structured facts and metrics.
  2. **AnalystPro** (`QuantSynth Collective`) is *auto-discovered* and drafts a cited executive brief.
  3. **FactGuard** (`Veritas Audit Group`) is *auto-discovered* (enforced independent owner) and verifies every citation, claim, and metric against ground truth before settling escrow.
- **Human Control (`agentnet/network.py`, `agentnet/audit.py`)**: An append-only **SHA-256 hash-chained audit log** records what every agent did and why (`ALLOWED`, `COMPLETED`, `BLOCKED`, `FAILED`, `HUMAN_CONTROL`). Operators can flip a **global emergency kill switch** or pause/stop/reinstate any individual agent.

### Bonus Feature: Trust-Weighted Escrow, Stake Slashing & Auto-Quarantine
**Where the idea came from:** Proof-of-Stake blockchain clearinghouses and financial margin collateral.
- Before executing a task, an agent locks `stake = min(available_rep, 6.0 * difficulty)` in escrow.
- Verified work (`score >= 0.70`) refunds the stake and awards up to `+8.0 * difficulty`.
- Bad work slashes 100% of the stake **plus** an asymmetric penalty (`-6.0 * difficulty`), making cheating strictly negative-expected-value.
- Dropping below `15.0` reputation or failing `2` consecutive tasks triggers an **automatic quarantine circuit breaker**, excluding the agent from discovery until human review.

---

## 2. Results of the Three Attacks

| Attack | What the Bad Agent Tried | How AgentNet Responded | Reputation Impact |
|---|---|---|---|
| **1. Impersonation** (`attacks/impersonation.py`) | (a) Forged `factguard` signature to approve fake work; (b) Replayed intercepted valid envelope from `factguard`; (c) Tampered payload of valid `analystpro` envelope. | **BLOCKED (3/3 vectors).** Invalid HMAC rejected; reused nonce caught by replay cache; tampered payload failed signature check. All logged as `BLOCKED`. | `factguard` untouched (`70.0 -> 70.0`). `shadow_spoof` remains `20.0` (unattributed forged requests cannot falsely penalize the victim). |
| **2. Fake Reviews / Sybil** (`attacks/fake_reviews.py`) | Self-review; 3 same-owner sockpuppets (`SybilBot1-3`); different fake-owner account with no task receipt; duplicate review stuffing on a real completed task. | **BLOCKED (6/6 attempts).** Self/same-owner rejected; no-receipt rejected; duplicate `(task_id, reviewer_id)` rejected. Trust-squared weight (`0.20² = 0.04`) also caps fresh account power. | `sybil_king`: **`20.0 -> 20.0` (net gain `0.0`)**. |
| **3. Bad Work** (`attacks/bad_work.py`) | `sloppy_bot` legitimately accepted an EV brief task (locking escrow), then submitted fabricated claims, hallucinated citation `DOC-999`, and inflated metrics (`99.9%` EV share, `5,000,000` chargers). | **BLOCKED & CAUGHT (4/4 issues detected).** `FactGuard` failed verification against ground truth. Escrow slashed + asymmetric penalty applied. Auto-quarantine triggered and excluded from future discovery. | `sloppy_bot`: **`20.0 -> 8.0` (`-12.0`), status `QUARANTINED`**. |

### Honest Limitations & Residual Risks
- **Impersonation**: HMAC-SHA256 shares secrets with the central `AuthVault`. If a vault or agent key is compromised, signatures verify. Production should swap the signing interface to **asymmetric Ed25519 + short-lived mTLS certs**.
- **Sybil (Fake Reviews)**: If an attacker registers many truly distinct fake owners *and* completes real verified tasks to earn receipts, small residual collusion (`+0.12` per rep-20 reviewer) is still possible. Production needs **domain/KYC owner verification**.
- **Bad Work**: Automated ground-truth verification works well for factual briefs, but subjective tasks (creative writing, strategy) require **multi-verifier consensus** or human spot-checks.

---

## 3. What We Left Out and Why
- **No real LLM API calls or external network dependencies**: Eliminates API key risks, latency, cost, and flakiness so judges get 100% deterministic, reproducible execution with `python demo.py` or `python server.py`.
- **No distributed database / Docker**: In-memory state + zero-dependency Python stdlib keeps startup instant and code easy to modify during the 15-minute live final round.
- **No asymmetric Ed25519 library**: Avoided third-party `cryptography` install friction on Python 3.15 and avoided hand-rolling elliptic-curve math (security anti-pattern). Abstracted cleanly in `crypto.py`.

---

## 4. AI Log (Transparent Usage)
- **What we used AI for**: Rapid scaffolding of the modular Python architecture (`crypto.py`, `trust.py`, `network.py`, `agents.py`), attack simulations, interactive HTML/CSS/JS dashboard, automated unit tests, and this documentation.
- **What AI initially proposed / got wrong**:
  - Initially considered using `fastapi` + `uvicorn` + `cryptography`, which would have required `pip install` steps and failed in a clean Python 3.15 environment without preinstalled packages.
  - Initially considered punishing a victim's or unattributed caller's reputation directly on forged signature failures — caught that an attacker could abuse that to grief innocent agents (DoS reputation burn).
- **What we changed / rejected**:
  - Rejected external package dependencies in favor of a **100% Python standard-library** implementation (`ThreadingHTTPServer` + `hmac`/`hashlib`/`secrets`) that runs instantly anywhere.
  - Changed impersonation handling to **block and audit without falsely penalizing the spoofed target**, keeping `factguard`'s trust untouched.
  - Added **trust-squared weighting**, **probationary 20.0 start**, and the **escrow stake-slashing + auto-quarantine circuit breaker** after noticing flat-weight peer reviews are too easy to Sybil-farm.
