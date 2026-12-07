"""Check explicit Solidity assertions in a trusted local contract using solc CHC."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile


def walk(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from walk(child)


def proof_report(artifact):
    return {"schema_version": 1, "mode": "proof", "artifact": artifact, "status": "unknown",
              "scope": "Built-in assertions declared in the selected contract under solc CHC semantics",
              "source_sha256": {}, "assertions": [], "diagnostics": []}


def prove(artifact, dependencies=()):
    source, contract = artifact.rsplit(":", 1)
    report = proof_report(artifact)
    try:
        source = Path(source).as_posix()
        paths = dict.fromkeys([source, *(Path(item).as_posix() for item in dependencies)])
        inputs = {name: Path(name).read_bytes() for name in paths}
        report["source_sha256"] = {name: hashlib.sha256(data).hexdigest() for name, data in inputs.items()}
        sources = {name: {"content": data.decode("utf-8")} for name, data in inputs.items()}
        content = inputs[source]
        settings = {"engine": "chc", "targets": ["assert"], "contracts": {source: [contract]},
                    "solvers": ["z3"], "timeout": 10000, "showProvedSafe": True,
                    "showUnsupported": True, "showUnproved": True}
        request = {"language": "Solidity", "sources": sources,
                   "settings": {"modelChecker": settings, "outputSelection": {"*": {"": ["ast"]}}}}
        with tempfile.TemporaryDirectory() as empty_base:
            run = subprocess.run(["solc", "--base-path", empty_base, "--standard-json"],
                                 input=json.dumps(request), capture_output=True, text=True, timeout=90)
        if run.returncode:
            raise ValueError(run.stderr or "Compiler failed")
        result = json.loads(run.stdout)
        safe = set()
        violations = set()
        blocked = False
        for diagnostic in result.get("errors", []):
            message = diagnostic["message"]
            loc = diagnostic.get("sourceLocation", {})
            if (diagnostic.get("errorCode") == "9576" and diagnostic["severity"] == "info"
                    and message == "CHC: Assertion violation check is safe!" and loc.get("file") == source):
                safe.add((loc["start"], loc["end"]))
            else:
                report["diagnostics"].append(diagnostic.get("formattedMessage", message))
                if (diagnostic.get("errorCode") == "6328" and loc.get("file") == source
                        and message.startswith("CHC: Assertion violation happens here.")):
                    violations.add((loc["start"], loc["end"]))
                if diagnostic["severity"] == "error" or (
                    diagnostic["severity"] == "warning" and diagnostic.get("errorCode") != "6328"
                ):
                    blocked = True
        nodes = result.get("sources", {}).get(source, {}).get("ast", {}).get("nodes", [])
        if set(result.get("sources", {})).difference(sources):
            raise ValueError("Imported files must be supplied explicitly with --proof-source")
        target = next((n for n in nodes if n["nodeType"] == "ContractDefinition" and n["name"] == contract), None)
        if target is None:
            raise ValueError("No compiled AST for selected contract")
        for node in walk(target):
            if node.get("nodeType") != "FunctionCall":
                continue
            kind = node["expression"].get("typeDescriptions", {}).get("typeIdentifier", "")
            if not kind.startswith("t_function_assert_"):
                continue
            start, size, _ = map(int, node["src"].split(":"))
            end = start + size
            span = (start, end)
            status, evidence = "unknown", "no_safe_finding"
            if span in violations:
                evidence = "reported_violation"
            elif blocked:
                evidence = "analysis_incomplete"
            elif span in safe:
                status, evidence = "proved", "chc_safe"
            report["assertions"].append({"start_byte": start, "end_byte": end,
                                         "expression": content[start:end].decode(),
                                         "status": status, "evidence": evidence})
        if not report["assertions"]:
            report["diagnostics"].append("No built-in assertions declared in the selected contract")
        elif all(a["status"] == "proved" for a in report["assertions"]):
            report["status"] = "proved"
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        report["diagnostics"].append(str(exc))
    return report
