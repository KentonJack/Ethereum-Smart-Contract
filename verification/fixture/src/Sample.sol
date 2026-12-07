// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;
contract Ledger {
    mapping(address => uint256) public balanceOf;
    constructor() { balanceOf[msg.sender] = 100; }
    function move(address to, uint256 amount) internal {
        balanceOf[msg.sender] -= amount;
        balanceOf[to] += amount;
    }
}
contract StandardSample is Ledger {
    function transfer(address to, uint256 amount) external returns (bool) {
        move(to, amount);
        return true;
    }
}
// Interface regression adapted from the catalog's B1 transfer-no-return example.
contract MissingReturnSample is Ledger {
    function transfer(address to, uint256 amount) external { move(to, amount); }
}

contract FalseReturnSample is Ledger {
    function transfer(address to, uint256 amount) external returns (bool) {
        move(to, amount);
        return false;
    }
}
