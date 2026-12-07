"""Check proof scope at the CLI, including byte offsets in a multi-contract source."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile


def check(source, contract, status, code, *options):
    run = subprocess.run([sys.executable, "../tokencheck.py", f"{source}:{contract}", "--prove", "--json", *options],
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

with tempfile.TemporaryDirectory(dir=".") as directory:
    root = Path(directory)
    (root / "Value.sol").write_text("// SPDX-License-Identifier: MIT\npragma solidity ^0.8.20;\n"
                                    "function value() pure returns (uint) { return 42; }\n")
    source = root / "Answer.sol"
    source.write_text('// SPDX-License-Identifier: MIT\npragma solidity ^0.8.20;\n'
                      'import {value} from "./Value.sol";\n'
                      'contract Answer { function verify() public pure { assert(value() == 42); } }\n')
    assert check(source, "Answer", "unknown", 2)["diagnostics"]
    dependency = root / "Value.sol"
    supplied = ("--proof-source", str(dependency))
    original = check(source, "Answer", "proved", 0, *supplied)
    assert original["source_sha256"] == {
        str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in (source, dependency)}
    dependency.write_bytes(dependency.read_bytes().replace(b"return 42", b"return 43"))
    changed = check(source, "Answer", "unknown", 2, *supplied)
    assert changed["assertions"][0]["evidence"] == "reported_violation"
    assert original["source_sha256"][str(source)] == changed["source_sha256"][str(source)]
    assert original["source_sha256"][str(dependency)] != changed["source_sha256"][str(dependency)]

token = Path("src/prefunded/PrefundedToken.sol")
prefunded = check(token, "PrefundedToken", "proved", 0, "--proof-source", str(token.with_name("OpeningBalances.sol")))
assert [(a["expression"], a["evidence"]) for a in prefunded["assertions"]] == [
    ("assert(balanceOf[msg.sender] + amount == opening)", "chc_safe")]
