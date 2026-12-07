// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract AssertedLedger {
    function debit(uint256 balance, uint256 amount) public pure returns (uint256) {
        require(amount <= balance);
        uint256 remaining = balance - amount;
        assert(remaining + amount == balance);
        return remaining;
    }
}
