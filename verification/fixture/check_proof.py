"""Check proof scope at the CLI, including byte offsets in a multi-contract source."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def check(source, contract, status, code):
    run = subprocess.run([sys.executable, "../tokencheck.py", f"{source}:{contract}", "--prove", "--json"],
                         capture_output=True, text=True)
    report = json.loads(run.stdout)
    assert (run.returncode, report["status"]) == (code, status), report
    data = source.read_bytes()
    for assertion in report["assertions"]:
        assert data[assertion["start_byte"]:assertion["end_byte"]].decode() == assertion["expression"]
    return report


proved = check(Path("src/AssertedLedger.sol"), "AssertedLedger", "proved", 0)
assert [a["evidence"] for a in proved["assertions"]] == ["chc_safe"]
with tempfile.TemporaryDirectory() as directory:
    source = Path(directory) / "Ledger.sol"
    source.write_text("""// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
// Débit
contract Other { function positive(uint x) public pure { assert(x > 0); } }
contract Mixed {
    function debit(uint balance, uint amount) public pure {
        require(amount <= balance);
        uint remaining = balance - amount;
        assert(remaining + amount == balance);
        assert(remaining < balance);
    }
}
contract Empty {}
""", encoding="utf-8")
    mixed = check(source, "Mixed", "unknown", 2)
    assert [(a["status"], a["evidence"]) for a in mixed["assertions"]] == [
        ("proved", "chc_safe"), ("unknown", "reported_violation")], mixed
    assert check(source, "Empty", "unknown", 2)["assertions"] == []
