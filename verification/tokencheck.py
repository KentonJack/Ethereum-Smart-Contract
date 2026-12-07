#!/usr/bin/env python3
"""Run ERC-20 transfer behavior checks against a local Foundry project."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HARNESS = """// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
interface Vm {
    function getCode(string calldata) external returns (bytes memory);
    function prank(address) external;
}
interface Token {
    function balanceOf(address) external view returns (uint256);
    function transfer(address, uint256) external returns (bool);
}
contract TokenBehaviorCheck {
    Vm constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));
    Token token;
    address holder;
    address recipient;
    function setUp() public {
        bytes memory code = abi.encodePacked(vm.getCode(ARTIFACT), hex"ARGS");
        address deployed;
        assembly { deployed := create(0, add(code, 32), mload(code)) }
        require(deployed.code.length > 0, "fixture: deployment failed");
        token = Token(deployed);
        holder = HOLDER;
        recipient = address(0xBEEF);
        if (recipient == holder) recipient = address(0xCAFE);
        require(token.balanceOf(holder) > 0, "fixture: holder needs opening balance");
    }
    function send(address to, uint256 amount) internal {
        vm.prank(holder);
        (bool ok, bytes memory data) = address(token).call(
            abi.encodeCall(Token.transfer, (to, amount)));
        require(ok, "transfer reverted");
        OPTIONAL_RETURN
        require(data.length == 32, "transfer must return one ABI word");
        require(abi.decode(data, (bool)), "transfer returned false");
    }
    function testZero() public {
        uint256 a = token.balanceOf(holder);
        uint256 b = token.balanceOf(recipient);
        send(recipient, 0);
        require(token.balanceOf(holder) == a && token.balanceOf(recipient) == b, "zero changed balance");
    }
    function testSelf() public {
        uint256 a = token.balanceOf(holder);
        send(holder, a);
        require(token.balanceOf(holder) == a, "self transfer changed balance");
    }
    function checkDebitAndCredit(uint256 amount) internal {
        uint256 a = token.balanceOf(holder);
        uint256 b = token.balanceOf(recipient);
        send(recipient, amount);
        require(token.balanceOf(holder) == a - amount, "sender debit mismatch");
        require(token.balanceOf(recipient) == b + amount, "recipient credit mismatch");
    }
    function testFullBalance() public {
        checkDebitAndCredit(token.balanceOf(holder));
    }
    function testFuzzTransfer(uint256 seed) public {
        checkDebitAndCredit(1 + seed % token.balanceOf(holder));
    }
}
"""
CHECKS = ("testZero()", "testSelf()", "testFullBalance()", "testFuzzTransfer(uint256)")


def run_checks(path, directory):
    run = subprocess.run(["forge", "test", "--root", ".", "--match-path", str(path), "--json"],
                         env=dict(os.environ, FOUNDRY_TEST=directory), capture_output=True, text=True)
    try:
        suite = json.loads(run.stdout)[f"{os.path.relpath(path)}:TokenBehaviorCheck"]["test_results"]
        checks = {}
        for name in CHECKS:
            result = suite.get(name, {})
            status = {"Success": "passed", "Failure": "failed"}.get(result.get("status"), "unknown")
            checks[name] = {"status": status, "reason": result.get("reason")}
            if name == "testFuzzTransfer(uint256)" and status == "passed":
                runs = result.get("kind", {}).get("Fuzz", {}).get("runs")
                checks[name]["runs"] = runs
                if type(runs) is not int or runs <= 0:
                    checks[name].update(status="unknown", reason="No confirmed positive-transfer fuzz runs")
        statuses = {check["status"] for check in checks.values()}
        if "unknown" in statuses:
            return "error", checks, suite.get("setUp()", {}).get("reason") or "Incomplete test execution"
        if "failed" in statuses:
            return "failed", checks, None
        if run.returncode == 0:
            return "passed", checks, None
    except (KeyError, AttributeError, ValueError, TypeError):
        pass
    return "error", {}, (run.stderr or run.stdout or "Invalid Forge output").strip()


class CliParser(argparse.ArgumentParser):
    def error(self, message):
        options = sys.argv[1:]
        if "--" in options:
            options = options[:options.index("--")]
        if "--json" not in options:
            super().error(message)
        if "--prove" in options:
            from proof import proof_report
            result = proof_report(getattr(self.arguments, "artifact", None))
            result["diagnostics"].append(message)
        else:
            result = {"schema_version": 1, "mode": "behavior", "status": "error",
                      "artifact": getattr(self.arguments, "artifact", None),
                      "return_policy": getattr(self.arguments, "return_policy", None),
                      "checks": {}, "detail": message}
        print(json.dumps(result))
        self.exit(2)


def main():
    import re
    parser = CliParser(description=__doc__)
    parser.arguments = argparse.Namespace()
    parser.add_argument("artifact", help="project-relative Source.sol:Contract")
    parser.add_argument("--constructor", help="ABI-encoded constructor arguments in hex")
    parser.add_argument("--holder", help="funded address (default: token deployer)")
    parser.add_argument("--return-policy", choices=("strict", "optional"),
                        help="accept an empty successful return under the optional policy")
    parser.add_argument("--prove", action="store_true", help="check explicit assertions using solc CHC")
    parser.add_argument("--proof-source", action="append", default=[], metavar="FILE",
                        help="include a trusted local Solidity import in proof mode (repeatable)")
    parser.add_argument("--json", action="store_true", help="emit one machine-readable result")
    args = parser.parse_args(namespace=parser.arguments)

    def report(status, checks, detail):
        print(json.dumps({"schema_version": 1, "mode": "behavior", "artifact": args.artifact,
                          "return_policy": args.return_policy, "status": status,
                          "checks": checks, "detail": detail}))
        return {"passed": 0, "failed": 1, "error": 2}[status]

    if not re.fullmatch(r"[\w./-]+\.sol:[A-Za-z_$][\w$]*", args.artifact):
        parser.error("expected Source.sol:Contract")
    if args.prove:
        if any(value is not None for value in (args.holder, args.constructor, args.return_policy)):
            parser.error("--holder, --constructor and --return-policy apply only to behavior checks")
        from proof import prove
        result = prove(args.artifact, args.proof_source)
        print(json.dumps(result, indent=None if args.json else 2))
        return 0 if result["status"] == "proved" else 2
    if args.proof_source:
        parser.error("--proof-source requires --prove")
    args.return_policy = args.return_policy or "strict"
    raw = (args.constructor or "").removeprefix("0x")
    if not re.fullmatch(r"(?:[a-fA-F0-9]{2})*", raw):
        parser.error("invalid constructor bytes")
    if args.holder and not re.fullmatch(r"0x[0-9a-fA-F]{40}", args.holder):
        parser.error("invalid holder address")
    holder = 'address(bytes20(hex"' + args.holder[2:] + '"))' if args.holder else "address(this)"
    harness = HARNESS.replace("HOLDER", holder).replace("ARGS", raw).replace("ARTIFACT", '"' + args.artifact + '"')
    optional = "if (data.length == 0) return;" if args.return_policy == "optional" else ""
    harness = harness.replace("OPTIONAL_RETURN", optional)
    # Unique test directory, leaving project files and existing tests untouched.
    with tempfile.TemporaryDirectory(prefix="tokencheck_", dir=".") as directory:
        path = Path(directory) / "TokenBehaviorCheck.t.sol"
        path.write_text(harness)
        try:
            status, checks, detail = run_checks(path, directory)
            if args.json:
                return report(status, checks, detail)
            for name, check in checks.items():
                reason = check["reason"] or ""
                if check.get("runs") is not None:
                    reason = f"{reason} ({check['runs']} runs)".strip()
                print(f"[{check['status'].upper()}] {name} {reason}".rstrip())
            if detail:
                print(detail, file=sys.stderr)
            return {"passed": 0, "failed": 1, "error": 2}[status]
        except FileNotFoundError:
            if args.json:
                return report("error", {}, "Install Foundry and put forge on PATH.")
            sys.stderr.write("Install Foundry and put forge on PATH.\n")
            return 2

if __name__ == "__main__":
    sys.exit(main())
