#!/usr/bin/env python3
"""Run ERC-20 transfer behavior checks against a local Foundry project."""
import argparse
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
    function testFuzzTransfer(uint256 seed) public {
        uint256 a = token.balanceOf(holder);
        uint256 b = token.balanceOf(recipient);
        uint256 amount = 1 + seed % a;
        send(recipient, amount);
        require(token.balanceOf(holder) == a - amount, "sender debit mismatch");
        require(token.balanceOf(recipient) == b + amount, "recipient credit mismatch");
    }
}
"""
def main():
    import re
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artifact", help="project-relative Source.sol:Contract")
    parser.add_argument("--constructor", default="", help="ABI-encoded constructor arguments in hex")
    parser.add_argument("--holder", help="funded address (default: token deployer)")
    parser.add_argument("--return-policy", choices=("strict", "optional"), default="strict",
                        help="accept an empty successful return under the optional policy")
    args = parser.parse_args()
    if not re.fullmatch(r"[\w./-]+\.sol:[A-Za-z_$][\w$]*", args.artifact):
        parser.error("expected Source.sol:Contract")
    raw = args.constructor.removeprefix("0x")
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
            run = subprocess.run(["forge", "test", "--root", ".", "--match-path", str(path),
                                  "--list"], env=dict(os.environ, FOUNDRY_TEST=directory),
                                 capture_output=True, text=True)
            if run.returncode or not all(name in run.stdout for name in
                                        ("testZero", "testSelf", "testFuzzTransfer")):
                sys.stderr.write(run.stdout + run.stderr + "\nCould not discover all checks.\n")
                return 2
            return subprocess.run(["forge", "test", "--root", ".", "--match-path", str(path), "-vv"],
                                  env=dict(os.environ, FOUNDRY_TEST=directory)).returncode
        except FileNotFoundError:
            sys.stderr.write("Install Foundry and put forge on PATH.\n")
            return 2

if __name__ == "__main__":
    sys.exit(main())
