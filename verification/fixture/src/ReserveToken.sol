// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

// An intentional minimum-balance policy for comparison with the fee-free profile.
contract ReserveToken {
    mapping(address => uint256) public balanceOf;

    constructor() { balanceOf[msg.sender] = 100; }

    function transfer(address to, uint256 value) external returns (bool) {
        if (msg.sender != to) {
            require(value < balanceOf[msg.sender], "keep one unit");
            balanceOf[msg.sender] -= value;
            balanceOf[to] += value;
        }
        return true;
    }
}
