"""Exercise the public CLI from the fixture project root."""
import json
import os
import subprocess
import sys


def check(artifact, expected, code, *args, env=None):
    run = subprocess.run([sys.executable, "../tokencheck.py", artifact, "--json", *args],
                         capture_output=True, text=True, env=env)
    report = json.loads(run.stdout)
    assert (run.returncode, report["status"]) == (code, expected), report
    assert report["artifact"] == artifact
    return report


holder = "0x" + "00" * 18 + "beef"
constructor = holder[2:].zfill(64) + format(500, "064x")
artifact = "src/AllocatedToken.sol:AllocatedToken"
result = check(artifact, "passed", 0, "--constructor", constructor, "--holder", holder)
assert len(result["checks"]) == 4 and all(c["status"] == "passed" for c in result["checks"].values())
result = check(artifact, "error", 2, "--constructor", constructor)
assert "holder needs opening balance" in result["detail"], result
result = check("src/Sample.sol:MissingReturnSample", "failed", 1)
assert "one ABI word" in result["checks"]["testZero()"]["reason"]
check("src/Sample.sol:MissingReturnSample", "passed", 0, "--return-policy", "optional")

for runs, status, code in [(0, "error", 2), (5, "passed", 0)]:
    result = check("src/Sample.sol:StandardSample", status, code,
                   env=dict(os.environ, FOUNDRY_FUZZ_RUNS=str(runs)))
    if runs == 0 and not result["checks"]:
        # Newer Foundry rejects zero runs before starting the suite.
        assert "fuzz.runs" in result["detail"] and "greater than 0" in result["detail"], result
        continue
    fuzz = result["checks"]["testFuzzTransfer(uint256)"]
    assert fuzz["runs"] == runs and fuzz["status"] == ("passed" if runs else "unknown")

for args, mode, status in [
    (["--return-policy", "typo"], "behavior", "error"),
    (["malformed", "--prove"], "proof", "unknown"),
    (["--prove"], "proof", "unknown"),
    (["src/AssertedLedger.sol:AssertedLedger", "--prove", "--holder", holder], "proof", "unknown"),
    (["src/AssertedLedger.sol:AssertedLedger", "--prove", "--return-policy", "strict"], "proof", "unknown"),
    (["src/AssertedLedger.sol:AssertedLedger", "--prove", "--constructor", ""], "proof", "unknown"),
    (["--unknown-option", "src/Sample.sol:StandardSample"], "behavior", "error"),
]:
    run = subprocess.run([sys.executable, "../tokencheck.py", "--json", *args],
                         capture_output=True, text=True)
    report = json.loads(run.stdout)
    assert (run.returncode, report["mode"], report["status"]) == (2, mode, status), report

check("src/prefunded/PrefundedToken.sol:PrefundedToken", "passed", 0)

# A reserve policy agrees on zero and self transfers but cannot empty the sender account.
reserved = check("src/ReserveToken.sol:ReserveToken", "failed", 1)
assert reserved["checks"]["testFullBalance()"] == {"status": "failed", "reason": "transfer reverted"}
assert reserved["checks"]["testSelf()"]["status"] == reserved["checks"]["testZero()"]["status"] == "passed"
