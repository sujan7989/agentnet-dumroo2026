"""Three collaborating AI agents (DataScout, AnalystPro, FactGuard) + corpus loader.

Real collaborative task: Produce a verified, cited Executive Clean-Tech Brief
from the local synthetic benchmark corpus (data/corpus.json).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List, Tuple

from .crypto import AgentCredentials
from .network import AgentNetwork


CORPUS_PATH = Path(__file__).resolve().parent.parent / "data" / "corpus.json"


def load_corpus(path: Path = CORPUS_PATH) -> Dict[str, Any]:
    with open(path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def extract_facts(topic: str, corpus: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """DataScout logic: extract matching documents, facts, and numeric metrics."""
    data = corpus or load_corpus()
    docs = [d for d in data["documents"] if topic == "all" or d["topic"] == topic]
    facts = []
    citations = []
    metrics = {}
    for doc in docs:
        citations.append(doc["doc_id"])
        for fact in doc["facts"]:
            facts.append({"doc_id": doc["doc_id"], "source": doc["source"], "statement": fact})
        for k, v in doc["metrics"].items():
            metrics[k] = {"value": v, "doc_id": doc["doc_id"]}
    return {
        "topic": topic,
        "document_count": len(docs),
        "citations": citations,
        "facts": facts,
        "metrics": metrics,
    }


def synthesize_brief(extracted: Dict[str, Any]) -> Dict[str, Any]:
    """AnalystPro logic: synthesize structured executive brief citing exact source facts."""
    metrics = extracted.get("metrics", {})
    facts = extracted.get("facts", [])
    citations = list(extracted.get("citations", []))

    highlights = []
    if "ev_share_percent" in metrics:
        highlights.append(
            f"Two-wheeler EV share reached {metrics['ev_share_percent']['value']}% "
            f"[{metrics['ev_share_percent']['doc_id']}]."
        )
    if "yoy_growth_percent" in metrics:
        highlights.append(
            f"YoY EV sales growth hit {metrics['yoy_growth_percent']['value']}% "
            f"[{metrics['yoy_growth_percent']['doc_id']}]."
        )
    if "pack_cost_usd_per_kwh" in metrics:
        highlights.append(
            f"LFP battery pack costs fell to ${metrics['pack_cost_usd_per_kwh']['value']}/kWh "
            f"[{metrics['pack_cost_usd_per_kwh']['doc_id']}]."
        )
    if "charging_stations" in metrics:
        highlights.append(
            f"Public fast-charging stations reached {metrics['charging_stations']['value']:,} "
            f"[{metrics['charging_stations']['doc_id']}]."
        )
    if "peak_shift_mw" in metrics:
        highlights.append(
            f"Smart chargers shifted {metrics['peak_shift_mw']['value']} MW of peak demand "
            f"[{metrics['peak_shift_mw']['doc_id']}]."
        )
    if "average_pue" in metrics:
        highlights.append(
            f"AI cluster PUE improved to {metrics['average_pue']['value']} "
            f"[{metrics['average_pue']['doc_id']}]."
        )

    # Fallback generic highlight
    if not highlights and facts:
        for f in facts[:3]:
            highlights.append(f"{f['statement']} [{f['doc_id']}]")

    return {
        "brief_title": f"Verified Executive Brief: {extracted.get('topic', 'general').replace('_', ' ').title()}",
        "executive_summary": " ".join(highlights),
        "cited_doc_ids": citations,
        "verified_claims": [
            {"claim": f["statement"], "doc_id": f["doc_id"]} for f in facts
        ],
        "reported_metrics": metrics,
    }


def verify_brief(brief: Dict[str, Any], corpus: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """FactGuard logic: independently audit every claim, citation, and metric against corpus."""
    data = corpus or load_corpus()
    doc_index = {d["doc_id"]: d for d in data["documents"]}

    issues: List[str] = []
    checks_passed = 0
    total_checks = 0

    cited = brief.get("cited_doc_ids", [])
    claims = brief.get("verified_claims", [])
    metrics = brief.get("reported_metrics", {})

    # Check 1: Must have non-empty summary and citations
    total_checks += 1
    if brief.get("executive_summary") and cited:
        checks_passed += 1
    else:
        issues.append("Missing executive summary or source citations")

    # Check 2: Every cited doc_id must exist in ground-truth corpus
    for doc_id in cited:
        total_checks += 1
        if doc_id in doc_index:
            checks_passed += 1
        else:
            issues.append(f"Hallucinated citation '{doc_id}' not found in corpus")

    # Check 3: Every claim must match a real statement in its cited document
    for item in claims:
        total_checks += 1
        doc_id = item.get("doc_id")
        claim = item.get("claim", "")
        doc = doc_index.get(doc_id)
        if doc and claim in doc["facts"]:
            checks_passed += 1
        else:
            issues.append(f"Unverified or fabricated claim under {doc_id}: '{claim[:80]}'")

    # Check 4: Every numeric metric must exactly match ground truth
    for key, payload in metrics.items():
        total_checks += 1
        doc_id = payload.get("doc_id")
        val = payload.get("value")
        doc = doc_index.get(doc_id)
        if doc and key in doc["metrics"] and doc["metrics"][key] == val:
            checks_passed += 1
        else:
            expected = doc["metrics"].get(key) if doc else "UNKNOWN_DOC"
            issues.append(f"Metric mismatch for '{key}' ({doc_id}): got {val}, expected {expected}")

    # Penalize completely empty claims/metrics submissions
    if not claims:
        total_checks += 1
        issues.append("Submission contained zero verifiable claims")

    score = round(checks_passed / total_checks, 3) if total_checks > 0 else 0.0
    passed = score >= 0.70 and len(issues) == 0

    return {
        "passed": passed,
        "quality_score": score,
        "checks_passed": checks_passed,
        "total_checks": total_checks,
        "issues": issues,
        "audit_note": (
            "All claims, citations, and metrics verified against source corpus."
            if passed
            else f"Verification failed with {len(issues)} issue(s)."
        ),
    }


def bootstrap_core_network() -> Tuple[AgentNetwork, Dict[str, AgentCredentials]]:
    """Create a fresh AgentNetwork with the 3 core collaborating agents."""
    net = AgentNetwork()
    creds: Dict[str, AgentCredentials] = {}

    _, creds["datascout"] = net.register_agent(
        agent_id="datascout",
        name="DataScout",
        owner="OpenResearch Lab",
        description="Extracts structured facts, metrics, and citations from approved local corpora.",
        capabilities=["data_retrieval", "source_extraction"],
        permissions=["corpus:read", "network:discover"],
        initial_reputation=58.0,
        trusted_bootstrap=True,
    )
    _, creds["analystpro"] = net.register_agent(
        agent_id="analystpro",
        name="AnalystPro",
        owner="QuantSynth Collective",
        description="Synthesizes extracted evidence into clear, cited executive briefs.",
        capabilities=["analysis", "brief_drafting", "summarization"],
        permissions=["brief:write", "network:discover"],
        initial_reputation=62.0,
        trusted_bootstrap=True,
    )
    _, creds["factguard"] = net.register_agent(
        agent_id="factguard",
        name="FactGuard",
        owner="Veritas Audit Group",
        description="Independently audits claims, citations, and numeric metrics against ground truth.",
        capabilities=["verification", "citation_audit", "quality_scoring"],
        permissions=["corpus:read", "audit:write"],
        initial_reputation=70.0,
        trusted_bootstrap=True,
    )
    return net, creds


def run_teamwork_pipeline(
    net: AgentNetwork,
    creds: Dict[str, AgentCredentials],
    topic: str = "ev_adoption",
) -> Dict[str, Any]:
    """Execute the full 3-agent collaborative pipeline with autonomous discovery."""
    corpus = load_corpus()

    # Step 1: DataScout extracts facts from the local corpus
    extracted = extract_facts(topic=topic, corpus=corpus)

    # Step 2: DataScout autonomously discovers the best analysis partner (NO human choice)
    ok, msg, analyst_matches = net.discover_partner(
        creds["datascout"].sign_envelope("discover", {"capability": "brief_drafting"}),
        required_capability="brief_drafting",
        required_permission="brief:write",
        prefer_independent_owner=True,
    )
    if not ok or not analyst_matches:
        return {"ok": False, "stage": "discover_analyst", "reason": msg or "No analyst found"}

    analyst_id = str(analyst_matches[0]["agent_id"])

    # Step 3: DataScout creates & assigns the brief-drafting task (escrow locked automatically)
    ok, msg, task = net.create_and_assign_task(
        creds["datascout"].sign_envelope("create_task", {"topic": topic, "assignee": analyst_id}),
        title=f"Draft Cited Executive Brief ({topic})",
        required_capability="brief_drafting",
        required_permission="brief:write",
        assignee_id=analyst_id,
        input_data=extracted,
        difficulty=1.0,
    )
    if not ok or task is None:
        return {"ok": False, "stage": "assign_task", "reason": msg}

    # Step 4: AnalystPro completes the brief and submits signed output
    if analyst_id not in creds:
        return {"ok": False, "stage": "execute_brief", "reason": f"Missing creds for {analyst_id}"}

    brief = synthesize_brief(extracted)
    ok, msg = net.submit_task_result(
        creds[analyst_id].sign_envelope("submit_result", {"task_id": task.task_id}),
        task_id=task.task_id,
        result=brief,
    )
    if not ok:
        return {"ok": False, "stage": "submit_result", "reason": msg}

    # Step 5: DataScout autonomously discovers an independent verifier (different owner!)
    ok, msg, verifier_matches = net.discover_partner(
        creds["datascout"].sign_envelope("discover", {"capability": "verification"}),
        required_capability="verification",
        required_permission="audit:write",
        exclude_ids={analyst_id},
        prefer_independent_owner=True,
    )
    if not ok or not verifier_matches:
        return {"ok": False, "stage": "discover_verifier", "reason": msg or "No verifier found"}

    verifier_id = str(verifier_matches[0]["agent_id"])

    # Step 6: FactGuard independently verifies every claim & metric against source corpus
    verdict = verify_brief(brief, corpus=corpus)
    ok, settle_msg, settle_info = net.finalize_task_verification(
        creds[verifier_id].sign_envelope("verify_task", {"task_id": task.task_id, "passed": verdict["passed"]}),
        task_id=task.task_id,
        verification=verdict,
    )
    if not ok:
        return {"ok": False, "stage": "verify_task", "reason": settle_msg}

    # Step 7: Requester submits a verified-task peer review
    rev_ok, rev_msg, review = net.submit_review(
        creds["datascout"].sign_envelope("submit_review", {"task_id": task.task_id, "target": analyst_id}),
        target_id=analyst_id,
        task_id=task.task_id,
        score=verdict["quality_score"],
        comment=f"Clean cited brief covering {extracted['document_count']} source docs.",
    )

    return {
        "ok": True,
        "topic": topic,
        "task_id": task.task_id,
        "pipeline": {
            "scout": "datascout",
            "discovered_analyst": analyst_matches[0],
            "discovered_verifier": verifier_matches[0],
        },
        "extracted_count": len(extracted["facts"]),
        "brief": brief,
        "verification": verdict,
        "settlement": settle_info,
        "peer_review": review.to_dict() if review else None,
        "review_status": rev_msg,
    }
