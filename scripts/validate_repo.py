#!/usr/bin/env python3
"""Strict repository validator for Ethical Hacking topics, docs, and challenge allowlist manifests."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml

try:
    from jsonschema import Draft202012Validator
except ImportError:
    Draft202012Validator = None  # type: ignore[assignment]


REPO_ROOT = Path(__file__).resolve().parent.parent
CONTENT_ROOT = REPO_ROOT / "content"
TOPICS_ROOT = CONTENT_ROOT / "topics"
SCHEMAS_ROOT = CONTENT_ROOT / "_templates" / "schemas"

ALLOWED_K8S_KINDS = {"Deployment", "Service", "ConfigMap", "Ingress", "NetworkPolicy", "Job"}
FORBIDDEN_K8S_CAP_ADD = {"SYS_ADMIN", "SYS_PTRACE", "NET_ADMIN", "NET_RAW", "DAC_OVERRIDE", "ALL"}


@dataclass
class Finding:
    severity: str  # "error" | "warning"
    path: str
    code: str
    message: str


def _rel(path: Path) -> str:
    try:
        return path.relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return str(path)


def _load_schema(name: str) -> dict[str, Any]:
    schema_path = SCHEMAS_ROOT / name
    with schema_path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def _validate_schema(data: Any, schema: dict[str, Any], path: Path, findings: list[Finding]) -> bool:
    if Draft202012Validator is None:
        findings.append(
            Finding(
                "error",
                _rel(path),
                "MISSING_JSONSCHEMA",
                "Python package 'jsonschema' is required. Install tooling deps: pip install pyyaml jsonschema.",
            )
        )
        return False

    validator = Draft202012Validator(schema)
    ok = True
    for err in sorted(validator.iter_errors(data), key=lambda e: list(e.path)):
        loc = ".".join(str(p) for p in err.path) or "<root>"
        findings.append(Finding("error", _rel(path), "SCHEMA_ERROR", f"{loc}: {err.message}"))
        ok = False
    return ok


def _parse_frontmatter(md_path: Path) -> tuple[dict[str, Any] | None, str]:
    text = md_path.read_text(encoding="utf-8")
    if not text.startswith("---"):
        return None, text
    parts = text.split("---", 2)
    if len(parts) < 3:
        return None, text
    meta = yaml.safe_load(parts[1])
    if not isinstance(meta, dict):
        return None, parts[2]
    return meta, parts[2]


def _validate_doc_file(doc_path: Path, findings: list[Finding]) -> None:
    meta, body = _parse_frontmatter(doc_path)
    if meta is None:
        findings.append(Finding("error", _rel(doc_path), "DOC_FRONTMATTER", "Missing or invalid YAML frontmatter."))
        return
    for req in ("title", "order", "read_time_minutes", "difficulty", "authors"):
        if req not in meta:
            findings.append(Finding("error", _rel(doc_path), "DOC_FIELD", f"Missing required frontmatter key '{req}'."))
    if "difficulty" in meta and meta["difficulty"] not in ("beginner", "intermediate", "advanced"):
        findings.append(
            Finding(
                "error",
                _rel(doc_path),
                "DOC_DIFFICULTY",
                "Frontmatter 'difficulty' must be one of: beginner, intermediate, advanced.",
            )
        )
    if not body.strip():
        findings.append(Finding("error", _rel(doc_path), "DOC_EMPTY", "Markdown module body cannot be empty."))


def _validate_k8s_container(
    container: dict[str, Any], manifest_path: Path, kind: str, findings: list[Finding]
) -> None:
    cname = container.get("name", "<unnamed>")
    sc = container.get("securityContext")
    if not isinstance(sc, dict):
        findings.append(
            Finding("error", _rel(manifest_path), "K8S_SECURITY_CONTEXT", f"{kind}/{cname}: missing securityContext.")
        )
        return

    if sc.get("privileged") is True:
        findings.append(Finding("error", _rel(manifest_path), "K8S_PRIVILEGED", f"{kind}/{cname}: privileged=true forbidden."))
    if sc.get("allowPrivilegeEscalation") is not False:
        findings.append(
            Finding(
                "error",
                _rel(manifest_path),
                "K8S_PRIV_ESC",
                f"{kind}/{cname}: allowPrivilegeEscalation must be explicitly false.",
            )
        )
    if sc.get("runAsNonRoot") is not True:
        findings.append(
            Finding("error", _rel(manifest_path), "K8S_ROOT", f"{kind}/{cname}: runAsNonRoot must be explicitly true.")
        )
    run_as_user = sc.get("runAsUser")
    if run_as_user is not None and (not isinstance(run_as_user, int) or run_as_user < 1000):
        findings.append(
            Finding("error", _rel(manifest_path), "K8S_UID", f"{kind}/{cname}: runAsUser must be >= 1000 (non-root).")
        )

    caps = sc.get("capabilities") or {}
    drop_caps = caps.get("drop") or []
    if "ALL" not in drop_caps:
        findings.append(
            Finding("error", _rel(manifest_path), "K8S_CAPS", f"{kind}/{cname}: capabilities.drop must include 'ALL'.")
        )
    add_caps = set(caps.get("add") or [])
    if add_caps & FORBIDDEN_K8S_CAP_ADD:
        findings.append(
            Finding(
                "error",
                _rel(manifest_path),
                "K8S_CAP_ADD",
                f"{kind}/{cname}: forbidden capabilities.add {sorted(add_caps & FORBIDDEN_K8S_CAP_ADD)}.",
            )
        )

    for port in container.get("ports") or []:
        if isinstance(port, dict) and port.get("hostPort") is not None:
            findings.append(Finding("error", _rel(manifest_path), "K8S_HOSTPORT", f"{kind}/{cname}: hostPort is forbidden."))

    resources = container.get("resources") or {}
    if not isinstance(resources.get("limits"), dict):
        findings.append(
            Finding("error", _rel(manifest_path), "K8S_LIMITS", f"{kind}/{cname}: resources.limits must be defined.")
        )

    for env_item in container.get("env") or []:
        if isinstance(env_item, dict) and env_item.get("name") == "EH_FLAG":
            findings.append(
                Finding(
                    "error",
                    _rel(manifest_path),
                    "K8S_ENV_FLAG",
                    f"{kind}/{cname}: EH_FLAG must not be injected as a Pod env var; mount /run/secrets/eh_flag instead.",
                )
            )


def _validate_k3s_dir(k3s_dir: Path, findings: list[Finding]) -> None:
    if not k3s_dir.is_dir():
        findings.append(Finding("error", _rel(k3s_dir), "K3S_DIR_MISSING", "runtime.k3s_manifests_dir does not exist."))
        return
    yaml_files = sorted(list(k3s_dir.glob("*.yaml")) + list(k3s_dir.glob("*.yml")))
    if not yaml_files:
        findings.append(Finding("error", _rel(k3s_dir), "K3S_EMPTY", "No YAML manifests found in k3s_manifests_dir."))
        return

    for mf in yaml_files:
        try:
            docs = [d for d in yaml.safe_load_all(mf.read_text(encoding="utf-8")) if d is not None]
        except yaml.YAMLError as exc:
            findings.append(Finding("error", _rel(mf), "YAML_PARSE", f"YAML parse error: {exc}"))
            continue

        for doc in docs:
            if not isinstance(doc, dict):
                findings.append(Finding("error", _rel(mf), "K8S_DOC", "Manifest document must be a YAML mapping."))
                continue
            kind = doc.get("kind")
            if kind not in ALLOWED_K8S_KINDS:
                findings.append(
                    Finding(
                        "error",
                        _rel(mf),
                        "K8S_KIND",
                        f"Kind '{kind}' is not allowlisted. Allowed: {sorted(ALLOWED_K8S_KINDS)}.",
                    )
                )
                continue

            if kind in ("Deployment", "Job"):
                pod_spec = (
                    doc.get("spec", {}).get("template", {}).get("spec", {})
                    if isinstance(doc.get("spec"), dict)
                    else {}
                )
                for forbidden in ("hostNetwork", "hostPID", "hostIPC"):
                    if pod_spec.get(forbidden) is True:
                        findings.append(
                            Finding("error", _rel(mf), "K8S_HOST_NS", f"{kind}: {forbidden}=true is forbidden.")
                        )
                for vol in pod_spec.get("volumes") or []:
                    if isinstance(vol, dict) and "hostPath" in vol:
                        findings.append(Finding("error", _rel(mf), "K8S_HOSTPATH", f"{kind}: hostPath volume is forbidden."))
                for container in pod_spec.get("containers") or []:
                    if isinstance(container, dict):
                        _validate_k8s_container(container, mf, kind, findings)
                for init_c in pod_spec.get("initContainers") or []:
                    if isinstance(init_c, dict):
                        _validate_k8s_container(init_c, mf, f"{kind}-init", findings)


def _validate_challenge(
    chal_dir: Path, topic_id: str, challenge_schema: dict[str, Any], findings: list[Finding], strict: bool
) -> None:
    manifest_path = chal_dir / "challenge.yaml"
    if not manifest_path.is_file():
        findings.append(Finding("error", _rel(chal_dir), "MISSING_MANIFEST", "Challenge directory missing challenge.yaml."))
        return

    try:
        data = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        findings.append(Finding("error", _rel(manifest_path), "YAML_PARSE", f"YAML parse error: {exc}"))
        return

    if not _validate_schema(data, challenge_schema, manifest_path, findings):
        return

    if data["topic_id"] != topic_id:
        findings.append(
            Finding(
                "error",
                _rel(manifest_path),
                "TOPIC_ID_MISMATCH",
                f"challenge.topic_id '{data['topic_id']}' does not match parent folder '{topic_id}'.",
            )
        )
    if data["id"] != chal_dir.name:
        findings.append(
            Finding(
                "error",
                _rel(manifest_path),
                "CHALLENGE_ID_MISMATCH",
                f"challenge.id '{data['id']}' must match directory name '{chal_dir.name}'.",
            )
        )

    runtime = data["runtime"]
    flag = data["flag"]
    driver = runtime["driver"]

    if driver == "docker":
        services = runtime.get("services") or []
        if not services:
            findings.append(Finding("error", _rel(manifest_path), "DOCKER_NO_SERVICES", "driver=docker requires runtime.services."))
        svc_map = {s["name"]: s for s in services}
        entry_svc = runtime["entry_service"]
        if entry_svc not in svc_map:
            findings.append(
                Finding("error", _rel(manifest_path), "ENTRY_MISSING", f"entry_service '{entry_svc}' not found in services.")
            )
        elif svc_map[entry_svc]["network_tier"] not in ("edge", "both"):
            findings.append(
                Finding(
                    "error",
                    _rel(manifest_path),
                    "ENTRY_NETWORK",
                    f"entry_service '{entry_svc}' must use network_tier 'edge' or 'both'.",
                )
            )
        for svc in services:
            env = svc.get("env") or {}
            if "EH_FLAG" in env:
                findings.append(
                    Finding(
                        "error",
                        _rel(manifest_path),
                        "ENV_FLAG_FORBIDDEN",
                        f"Service '{svc['name']}' sets EH_FLAG in env; use flag.mode dynamic_file or datastore_init.",
                    )
                )
            if "169.254.169.254" in json.dumps(svc):
                findings.append(
                    Finding(
                        "warning",
                        _rel(manifest_path),
                        "IMDS_IP_LITERAL",
                        f"Service '{svc['name']}' references 169.254.169.254; prefer 'http://imds.internal'.",
                    )
                )

        if flag["mode"] == "dynamic_file":
            target = flag.get("flag_target_service")
            if not target or target not in svc_map:
                findings.append(
                    Finding(
                        "error",
                        _rel(manifest_path),
                        "FLAG_TARGET",
                        "flag.mode=dynamic_file requires valid flag_target_service in runtime.services.",
                    )
                )
        elif flag["mode"] == "datastore_init":
            inits = runtime.get("init_steps") or []
            if not any(step.get("receives_flag") for step in inits):
                findings.append(
                    Finding(
                        "error",
                        _rel(manifest_path),
                        "FLAG_INIT_MISSING",
                        "flag.mode=datastore_init requires at least one init_step with receives_flag: true.",
                    )
                )

    elif driver == "k3s":
        k3s_rel = runtime.get("k3s_manifests_dir")
        if not k3s_rel:
            findings.append(Finding("error", _rel(manifest_path), "K3S_DIR_REQUIRED", "driver=k3s requires k3s_manifests_dir."))
        else:
            _validate_k3s_dir(chal_dir / k3s_rel, findings)

    sol = data["solution"]
    writeup_file = chal_dir / sol["writeup_path"]
    verify_file = chal_dir / sol["verify_script"]
    if not writeup_file.is_file():
        findings.append(Finding("error", _rel(manifest_path), "WRITEUP_MISSING", f"Missing writeup at {sol['writeup_path']}."))
    if not verify_file.is_file():
        findings.append(Finding("error", _rel(manifest_path), "VERIFY_MISSING", f"Missing verify script at {sol['verify_script']}."))
    elif strict:
        v_text = verify_file.read_text(encoding="utf-8")
        if "labs.localhost" in v_text and "Host" not in v_text:
            findings.append(
                Finding(
                    "warning",
                    _rel(verify_file),
                    "VERIFY_HOST_HEADER",
                    "verify.py mentions labs.localhost without an explicit 'Host' header; Windows DNS requires connecting to 127.0.0.1:8080 with Host header.",
                )
            )


def validate_repo(strict: bool = False) -> tuple[list[Finding], int, int]:
    findings: list[Finding] = []
    topic_schema = _load_schema("topic.schema.json")
    challenge_schema = _load_schema("challenge.schema.json")

    topic_count = 0
    challenge_count = 0

    if not TOPICS_ROOT.is_dir():
        findings.append(Finding("warning", _rel(TOPICS_ROOT), "NO_TOPICS_DIR", "No content/topics directory found yet."))
        return findings, 0, 0

    for topic_dir in sorted(p for p in TOPICS_ROOT.iterdir() if p.is_dir()):
        topic_yaml = topic_dir / "topic.yaml"
        if not topic_yaml.is_file():
            findings.append(Finding("error", _rel(topic_dir), "MISSING_TOPIC_YAML", "Topic directory missing topic.yaml."))
            continue
        topic_count += 1
        try:
            tdata = yaml.safe_load(topic_yaml.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            findings.append(Finding("error", _rel(topic_yaml), "YAML_PARSE", f"YAML parse error: {exc}"))
            continue

        if not _validate_schema(tdata, topic_schema, topic_yaml, findings):
            continue
        if tdata["id"] != topic_dir.name:
            findings.append(
                Finding(
                    "error",
                    _rel(topic_yaml),
                    "TOPIC_ID_MISMATCH",
                    f"topic.id '{tdata['id']}' must match directory name '{topic_dir.name}'.",
                )
            )

        docs_dir = topic_dir / "docs"
        if not docs_dir.is_dir() or not list(docs_dir.glob("*.md")):
            findings.append(Finding("error", _rel(topic_dir), "NO_DOCS", "Topic must include at least one docs/*.md module."))
        else:
            for doc_file in sorted(docs_dir.glob("*.md")):
                _validate_doc_file(doc_file, findings)

        challenges_dir = topic_dir / "challenges"
        if challenges_dir.is_dir():
            for chal_dir in sorted(p for p in challenges_dir.iterdir() if p.is_dir()):
                challenge_count += 1
                _validate_challenge(chal_dir, topic_dir.name, challenge_schema, findings, strict)

    return findings, topic_count, challenge_count


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate Ethical Hacking repository topics, docs, and challenges.")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as errors.")
    parser.add_argument("--json", action="store_true", help="Emit structured JSON report to stdout.")
    args = parser.parse_args()

    findings, topic_count, challenge_count = validate_repo(strict=args.strict)
    errors = [f for f in findings if f.severity == "error" or (args.strict and f.severity == "warning")]

    if args.json:
        payload = {
            "ok": len(errors) == 0,
            "topics": topic_count,
            "challenges": challenge_count,
            "findings": [asdict(f) for f in findings],
        }
        print(json.dumps(payload, indent=2))
    else:
        print(f"Validated {topic_count} topics, {challenge_count} challenges.")
        for f in findings:
            prefix = "ERROR" if f.severity == "error" else "WARN"
            print(f"[{prefix}] {f.path} ({f.code}): {f.message}")
        if not errors:
            print("OK: Repository content and allowlist security checks passed.")

    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
