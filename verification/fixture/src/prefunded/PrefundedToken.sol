// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import {OpeningBalances} from "./OpeningBalances.sol";

contract PrefundedToken is OpeningBalances {
    function transfer(address to, uint256 amount) external returns (bool) {
        uint256 opening = balanceOf[msg.sender];
        require(amount <= opening);
        if (to != msg.sender) {
            balanceOf[msg.sender] = opening - amount;
            balanceOf[to] += amount;
            assert(balanceOf[msg.sender] + amount == opening);
        }
        return true;
    }
}
