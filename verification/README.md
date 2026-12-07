# Check a token's transfer behavior

From a trusted Foundry project root with Python 3.9+ and Foundry on PATH, run:

    python /path/to/tokencheck.py src/MyToken.sol:MyToken

The runner compiles the project, creates a fresh local deployment per test, and checks the returned boolean and observed balances for a zero transfer, a full-balance self-transfer, and fuzzed positive transfers. Its default holder is the deployer. Pass `--constructor HEX` for ABI-encoded arguments and `--holder 0x...` for a different constructor-funded account. A missing funded fixture is a setup failure. The target must be among the project's compiled sources. The harness needs a Solidity 0.8.20-compatible compiler. Run locally with Foundry's default unfiltered test settings.

This profile assumes ordinary fee-free transfers to an unrestricted recipient. It does not cover events, allowances, proxy initialization or arbitrary call sequences. Fuzz runs sample inputs. The separate transfer.smt2 model has its own proof scope.

## Try the regression pair

    cd verification/fixture
    python ../tokencheck.py src/Sample.sol:StandardSample
    python ../tokencheck.py src/Sample.sol:MissingReturnSample

Expect the first command to pass and the second to report “transfer must return one ABI word”. The second fixture adapts the [catalog's missing-return example](https://github.com/KentonJack/awesome-buggy-erc20-tokens/blob/master/ERC20_token_issue_list.md#b1-transfer-no-return) to modern Solidity.

## Caller return policy

The default strict caller requires an ABI-encoded true. For callers that accept empty return data after a successful call, pass `--return-policy optional`. Both modes still check the observed balance changes and reject an explicit false. To compare both caller assumptions on the same source, repeat the MissingReturnSample command above with the optional flag.
