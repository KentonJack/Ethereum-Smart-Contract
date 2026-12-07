// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

abstract contract OpeningBalances {
    mapping(address => uint256) public balanceOf;

    constructor() {
        balanceOf[msg.sender] = 90;
        balanceOf[address(0xBEEF)] += 10;
    }
}
