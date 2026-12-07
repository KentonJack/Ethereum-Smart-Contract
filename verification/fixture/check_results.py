"""Exercise the public CLI from the fixture project root."""
import json
import subprocess
import sys


def check(artifact, expected, code, *args):
    run = subprocess.run([sys.executable, "../tokencheck.py", artifact, "--json", *args],
                         capture_output=True, text=True)
    report = json.loads(run.stdout)
    assert (run.returncode, report["status"]) == (code, expected), report
    assert report["artifact"] == artifact
    return report


holder = "0x" + "00" * 18 + "beef"
constructor = holder[2:].zfill(64) + format(500, "064x")
artifact = "src/AllocatedToken.sol:AllocatedToken"
result = check(artifact, "passed", 0, "--constructor", constructor, "--holder", holder)
assert len(result["checks"]) == 3 and all(c["status"] == "passed" for c in result["checks"].values())
result = check(artifact, "error", 2, "--constructor", constructor)
assert "holder needs opening balance" in result["detail"], result
result = check("src/Sample.sol:MissingReturnSample", "failed", 1)
assert "one ABI word" in result["checks"]["testZero()"]["reason"]
check("src/Sample.sol:MissingReturnSample", "passed", 0, "--return-policy", "optional")
