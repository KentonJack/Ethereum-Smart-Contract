# Check a token's transfer behavior

From a trusted Foundry project root with Python 3.9+ and Foundry on PATH, run:

    python /path/to/tokencheck.py src/MyToken.sol:MyToken

The runner compiles the project, creates a fresh local deployment per test, and checks the returned boolean and observed balances for a zero transfer, a full-balance self-transfer, a full-balance transfer to a distinct recipient, and fuzzed positive transfers. Its default holder is the deployer. Pass `--constructor HEX` for ABI-encoded arguments and `--holder 0x...` for a different constructor-funded account. A missing funded fixture is a setup failure. The target must be among the project's compiled sources. The harness needs a Solidity 0.8.20-compatible compiler. Run locally with Foundry's default unfiltered test settings.

This profile assumes ordinary fee-free transfers to an unrestricted recipient. It does not cover events, allowances, proxy initialization or arbitrary call sequences. Fuzz runs sample inputs. The separate transfer.smt2 model has its own proof scope.

## Try the regression pair

    cd verification/fixture
    python ../tokencheck.py src/Sample.sol:StandardSample
    python ../tokencheck.py src/Sample.sol:MissingReturnSample

Expect the first command to pass and the second to report “transfer must return one ABI word”. The second fixture adapts the [catalog's missing-return example](https://github.com/KentonJack/awesome-buggy-erc20-tokens/blob/master/ERC20_token_issue_list.md#b1-transfer-no-return) to modern Solidity.

## Caller return policy

The default strict caller requires an ABI-encoded true. For callers that accept empty return data after a successful call, pass `--return-policy optional`. Both modes still check the observed balance changes and reject an explicit false. To compare both caller assumptions on the same source, repeat the MissingReturnSample command above with the optional flag.

## Machine-readable behavior results

Add `--json` to emit one JSON document. Exit 0 means all four named checks passed, 1 means a behavior check failed, and 2 means the checks could not complete. Inspect `status`, `checks` and `detail`. A passing fuzz test includes the observed sample count in `checks["testFuzzTransfer(uint256)"]["runs"]`. Zero or unreported runs produce an incomplete result (exit 2) in either output format. With `--json`, argument errors also produce a single result in the requested mode. The independent AllocatedToken fixture exercises ABI-encoded constructor funding and a non-deployer holder.

## Prove assertions in a local source

From the fixture directory, with native solc 0.8.20 on PATH and its compatible Z3 4.12 shared library installed:

    python3 ../tokencheck.py src/AssertedLedger.sol:AssertedLedger --prove --json

For a contract with local imports, pass each dependency (including transitive imports) as a project-relative source unit. From the fixture directory:

    python3 ../tokencheck.py src/prefunded/PrefundedToken.sol:PrefundedToken --prove --json --proof-source src/prefunded/OpeningBalances.sol

This example funds both the sender and recipient at deployment. Its transfer assertion checks the sender debit when the accounts differ. Run the same artifact without proof options to exercise its return value and observed balances with Foundry.

Supply your own Solidity contract with built-in `assert(...)` statements. The report records the SHA-256 digest of every supplied file in `source_sha256` once the inputs are read. Use these digests to compare the exact bytes between runs. The report names each assertion declared directly in the selected contract, its UTF-8 byte range (end exclusive), and its status. Only an explicit safe finding from solc's CHC engine at that exact source range counts as proved. Exit 0 requires at least one assertion and all listed assertions proved. Exit 2 means unknown. Each assertion includes an `evidence` field. `chc_safe` identifies a proved range, `reported_violation` identifies a range where CHC reported a violation, and `analysis_incomplete` or `no_safe_finding` explains other unknown results. Read diagnostics for counterexamples, unsupported analysis, compiler errors or a missing solver. Other compiler warnings conservatively prevent a proof. The model uses the Solidity source and its preconditions. Reachability of those preconditions is a separate question. Proof mode rejects constructor, holder and caller-policy options because those inputs describe a specific Foundry execution.
