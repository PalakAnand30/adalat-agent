"""Immutable dev-selected test pre-registration and bounded Phase C authorization."""

import json
import subprocess
from pathlib import Path

from adalat_agent.config import load_configs
from adalat_agent.data.io import sha256_file, write_json
from adalat_agent.eval.judging import MAX_FORMAT_ATTEMPTS, MAX_OUTPUT, RUBRIC_VERSION
from adalat_agent.eval.ledger import PersistentCostLedger, ledger_state, read_jsonl
from adalat_agent.eval.protocol import estimate
from adalat_agent.models.budget import BudgetExceeded, usage_cost
from adalat_agent.retrieval.provenance import content_hash
from adalat_agent.retrieval.study import protect_index
from adalat_agent.schemas import TokenUsage

DIRECTORY = Path("results/v1_1/test_evaluation")
REGISTRATION = Path("configs/v1_1/test_preregistration.json")
TEST_FILE = Path("results/release/inputs/test.jsonl")
LEDGER = Path("results/v1_1/cost_ledger.jsonl")
LABEL = "v1.1, configuration selected on dev after v1.0 results"
ROLE_CAPS = {"generation": 2.40, "judge": 1.20, "failure_review": 0.40}
CALL_CAPS = {"judge": 1000, "failure_review": 120}


def scientific_paths(root):
    paths = []
    for directory in ("agent", "baselines", "models", "tools"):
        paths += list((root / "src/adalat_agent" / directory).glob("*.py"))
    paths += [
        root / "src/adalat_agent" / name
        for name in (
            "config.py",
            "schemas.py",
            "retrieval/core.py",
            "retrieval/store.py",
            "retrieval/embeddings.py",
            "retrieval/dev_evaluation.py",
            "eval/judging.py",
            "eval/test_evaluation.py",
            "eval/failures.py",
            "eval/posthoc.py",
            "eval/posthoc_protocol.py",
            "eval/posthoc_metrics.py",
            "eval/metrics.py",
            "eval/bootstrap.py",
            "eval/ledger.py",
        )
    ]
    paths += [
        root / "configs" / name
        for name in ("data.yaml", "retrieval.yaml", "agent.yaml", "models.yaml", "eval.yaml")
    ]
    paths.append(root / "uv.lock")
    return sorted(set(paths))


def register(root):
    """Read dev evidence and opaque hashes only; never open test records here."""
    protect_index(root)
    config = load_configs(root / "configs")
    evidence_path = root / "results/v1_1/retrieval_investigation.json"
    evidence = json.loads(evidence_path.read_text())
    selected = evidence["end_to_end"]["recommended_configuration"]
    if evidence["end_to_end"]["status"] != "complete" or selected != "hybrid_minilm_balanced":
        raise ValueError("This protocol implements only the completed dev recommendation")
    baseline = json.loads((root / "results/v1_1/documentation_audit/baseline.json").read_text())
    counts = json.loads((root / "results/metrics.json").read_text())["systems"]["S2"]["n_questions"]
    record = {
        "label": LABEL,
        "phase_approval": "Owner requested continue to Phase C",
        "systems": ["S2", "S4"],
        "questions_per_system": counts,
        "test_file": str(TEST_FILE),
        "test_sha256": baseline["sha256"][str(TEST_FILE)],
        "configuration": selected,
        "retrieval_changed_from_v1_0": False,
        "interpretation": "Dev-selected replication; no new retriever was selected",
        "outputs": str(DIRECTORY),
        "retrieval": config.retrieval.model_dump(),
        "agent": config.agent.model_dump(),
        "model": config.models.large.model_dump(),
        "judge": {
            "model": getattr(config.models, config.models.judge).model_dump(),
            "rubric": RUBRIC_VERSION,
            "max_output_tokens": MAX_OUTPUT,
            "format_attempts": MAX_FORMAT_ATTEMPTS,
            "seed": 42,
            "temperature": 0,
        },
        "abstention_instruction_changed": False,
        "s5_included": False,
        "s5_omission": "Its full conservative generation bound exceeds the USD 1 extra allowance",
        "s5_generation_upper_bound_usd": estimate(config, {"S5": counts})["cost_upper_bound_usd"],
        "stage_usd_caps": ROLE_CAPS,
        "failure_policy": "primary-failure-v1; original rules then fixed AI residual review",
        "failure_review_limitations": (
            "Residual review uses saved judge decisions and answer/gold-point text; "
            "it is not independent gold/judge validation"
        ),
        "bootstrap": {"resamples": 1000, "seed": 42, "confidence_level": 0.95},
        "dev_evidence_sha256": sha256_file(evidence_path),
        "dev_selection_evidence": {
            name: {s: values[s]["answer_correctness_answerable"] for s in ("S2", "S4")}
            for name, values in evidence["end_to_end"]["systems"].items()
        },
        "cache_policy": "Test-only cache; no v1.0 test cache; resume identical requests only",
        "execution_policy": (
            "One fixed evaluation; preserve attempts; resume quota interruptions; "
            "never retry normally completed answers"
        ),
        "routing": (
            "Shared prompt accounting; provider cooldowns excluded from active latency "
            "and separately logged"
        ),
        "source_sha256": {str(p.relative_to(root)): sha256_file(p) for p in scientific_paths(root)},
    }
    target = root / REGISTRATION
    if target.exists() and json.loads(target.read_text()) != record:
        raise ValueError("Pre-registration already exists; never silently replace it")
    write_json(target, record)
    marker = "## v1.1 pre-registration"
    log = root / "DECISIONS.md"
    if marker not in log.read_text():
        text = (
            f"\n{marker}\n\n"
            f"Register `{selected}` for S2 and S4 on the frozen test split, once. "
            "The completed dev investigation recommends retaining the original balanced "
            "MiniLM hybrid. Both alternatives' answerable correctness and paired intervals "
            "are recorded in `results/v1_1/retrieval_investigation.json`; no test answer, "
            "retrieval outcome or gold text was inspected for this choice.\n\n"
            "Retain the pinned MiniLM revision, normalized inner-product FAISS search, "
            "overlapping paragraph windows, BM25 parameters, balanced reciprocal-rank "
            "fusion and candidate depth from the original retrieval settings. Keep the "
            "model, prompt, seed, temperature, tool set, abstention instruction and all "
            "agent budgets unchanged. The fixed v1.0 correctness/faithfulness evaluator "
            "and judge settings are reused. The full exact configuration is in "
            f"`{REGISTRATION}` (SHA-256 `{sha256_file(target)}`).\n\n"
            "No retrieval change was selected, so this is a post-hoc replication rather "
            "than evidence that a retrieval fix caused improvement. Report it as "
            f'"{LABEL}" alongside every unchanged v1.0 result. Provider aliases are '
            "unversioned; differences can reflect backend variation despite fixed seeds. "
            "Omit optional S5 because its full conservative generation bound exceeds "
            "the extra-dollar condition. No additional candidate or test split is allowed.\n\n"
            "Use a new test-only response cache and separate output/counter paths. "
            "Retain shared prompt accounting across keys and quota-aware resumption. "
            "Resume operational quota interruptions without retrying a normally completed "
            "answer. Active latency excludes separately logged external quota queues. "
            "Failure labels retain the original automatic precedence and use a fixed "
            "AI review for residual cases; they remain diagnostic hypotheses.\n\n"
            "Commit this registration before inference. Phase approval does not authorize "
            "API spending: print a separate full generation/judging/analysis estimate and "
            "wait for the owner's explicit Run it. Enforce the shared sprint ceiling and "
            "the approved stage call, token and USD limits. Stop after Phase C; do not "
            "perform human-spot-check work or push remotely.\n"
        )
        log.write_text(log.read_text() + text)
    return record


def operational_correction(root, record):
    """A committed, disclosed bookkeeping fix cannot change any registered setting."""
    path = root / "configs/v1_1/test_accounting_correction.json"
    if not path.exists():
        return {}
    fix = json.loads(path.read_text())
    if fix["original_registration_sha256"] != sha256_file(root / REGISTRATION):
        raise ValueError("Operational correction references another registration")
    allowed = {"src/adalat_agent/eval/posthoc.py", "src/adalat_agent/eval/posthoc_protocol.py"}
    changes = fix["source_corrections"]
    if set(changes) != allowed or any(
        changes[n]["old_sha256"] != record["source_sha256"][n] for n in changes
    ):
        raise ValueError("Correction cannot override model, prompt, evaluator or retrieval sources")
    commit = subprocess.run(
        ["git", "log", "-1", "--format=%H", "--", str(path.relative_to(root))],
        cwd=root,
        text=True,
        capture_output=True,
        check=True,
    ).stdout.strip()
    if not commit:
        raise ValueError("Operational correction must be committed before resuming")
    saved = subprocess.run(
        ["git", "show", f"{commit}:{path.relative_to(root)}"],
        cwd=root,
        text=True,
        capture_output=True,
        check=True,
    ).stdout
    log = subprocess.run(
        ["git", "show", f"{commit}:DECISIONS.md"],
        cwd=root,
        text=True,
        capture_output=True,
        check=True,
    ).stdout
    if content_hash(json.loads(saved)) != content_hash(fix) or sha256_file(path) not in log:
        raise ValueError("Committed correction or its decision-log disclosure differs")
    return {name: value["new_sha256"] for name, value in changes.items()}


def checked_registration(root):
    protect_index(root)
    record = json.loads((root / REGISTRATION).read_text())
    if sha256_file(root / TEST_FILE) != record["test_sha256"]:
        raise ValueError("Frozen test hash changed")
    corrections = operational_correction(root, record)
    for name, digest in record["source_sha256"].items():
        digest = corrections.get(name, digest)
        if sha256_file(root / name) != digest:
            raise ValueError(f"Pre-registered scientific source/settings changed: {name}")
    result = subprocess.run(
        ["git", "log", "-1", "--format=%H", "--", str(REGISTRATION)],
        cwd=root,
        text=True,
        capture_output=True,
        check=False,
    )
    commit = result.stdout.strip()
    if result.returncode or not commit:
        raise ValueError("Pre-registration must be committed before test evaluation")
    committed = subprocess.run(
        ["git", "show", f"{commit}:{REGISTRATION}"], cwd=root, capture_output=True, check=True
    ).stdout
    if content_hash(json.loads(committed)) != content_hash(record):
        raise ValueError("Committed pre-registration differs")
    log = subprocess.run(
        ["git", "show", f"{commit}:DECISIONS.md"],
        cwd=root,
        text=True,
        capture_output=True,
        check=True,
    ).stdout
    if "## v1.1 pre-registration" not in log or sha256_file(root / REGISTRATION) not in log:
        raise ValueError("Decision log registration was not committed with the configuration")
    return record, commit


def prepare(root):
    record, commit = checked_registration(root)
    config = load_configs(root / "configs")
    count = record["questions_per_system"]
    generation = estimate(config, {s: count for s in record["systems"]})
    generation.pop("phase5_spending_cap_usd")
    known, uncertain, active = ledger_state(root / LEDGER)
    if active:
        raise ValueError("Another request is active; preflight must not disturb its reservation")
    price = config.models.large
    stages = {
        "generation": {
            "max_calls": generation["max_model_calls"],
            "max_tokens": generation["max_combined_tokens"],
            "usd_bound": generation["cost_upper_bound_usd"],
        }
    }
    for stage, calls in CALL_CAPS.items():
        stages[stage] = {
            "max_calls": calls,
            "max_tokens": calls * (7000 + MAX_OUTPUT),
            "usd_bound": calls
            * (
                7000 * price.input_usd_per_million_tokens
                + MAX_OUTPUT * price.output_usd_per_million_tokens
            )
            / 1e6,
        }
    for stage, values in stages.items():
        values["additional_usd_cap"] = ROLE_CAPS[stage]
    dev = json.loads((root / "results/v1_1/retrieval_investigation.json").read_text())
    selected = dev["end_to_end"]["systems"][record["configuration"]]
    planning = count * sum(
        selected[s]["nominal_usd_per_task"]["estimate"] for s in record["systems"]
    )
    result = {
        "scope": LABEL,
        "preregistration_commit": commit,
        "preregistration_sha256": sha256_file(root / REGISTRATION),
        "systems": record["systems"],
        "episodes": count * len(record["systems"]),
        "stages": stages,
        "max_model_calls": sum(r["max_calls"] for r in stages.values()),
        "max_tokens": sum(r["max_tokens"] for r in stages.values()),
        "unconstrained_usd_bound": sum(r["usd_bound"] for r in stages.values()),
        "generation_planning_usd_from_dev": planning,
        "sprint_known_usd": known,
        "sprint_uncertain_usd": uncertain,
        "additional_usd_cap": sum(ROLE_CAPS.values()),
        "cumulative_usd_cap": min(5, known + uncertain + sum(ROLE_CAPS.values())),
        "sprint_usd_cap": 5,
        "requires_explicit_run_it": True,
        "new_model_calls": 0,
    }
    if result["additional_usd_cap"] > 5 - known - uncertain:
        raise ValueError("Requested stage caps do not fit the remaining sprint ceiling")
    path = root / DIRECTORY / "preflight.json"
    if path.exists() and json.loads(path.read_text()) != result:
        raise ValueError("Saved preflight changed; never overwrite an authorized evaluation")
    write_json(path, result)
    print(json.dumps(result, indent=2), flush=True)
    return result


class PhaseCLedger(PersistentCostLedger):
    """Enforce both the shared sprint cap and independent approved stage caps."""

    def __init__(self, root, approval, stage):
        self.stage, self.approval = stage, approval
        super().__init__(root / LEDGER, approval["cumulative_usd_cap"])

    def reserve(self, input_bound, max_output, config):
        requests = {}
        for event in read_jsonl(self.path):
            identifier = event["reservation_id"]
            if event["event"] == "reserve":
                requests[identifier] = {**event, "outcome": "pending", "actual": 0}
            else:
                requests[identifier].update(outcome=event["event"], actual=event.get("actual", 0))
        spent = sum(
            (
                r["actual"]
                if r["outcome"] == "settle"
                else r["amount"]
                if r["outcome"] in ("pending", "uncertain")
                else 0
            )
            for r in requests.values()
            if r.get("context", {}).get("phase") == "C" and r["context"].get("stage") == self.stage
        )
        bound = usage_cost(TokenUsage(input_tokens=input_bound, output_tokens=max_output), config)
        if spent + bound > self.approval["stages"][self.stage]["additional_usd_cap"] + 1e-12:
            raise BudgetExceeded("Approved Phase C stage USD ceiling would be exceeded")
        return super().reserve(input_bound, max_output, config)
