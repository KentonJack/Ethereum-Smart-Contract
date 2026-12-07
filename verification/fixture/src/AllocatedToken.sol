// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

contract AllocatedToken {
    mapping(address => uint256) private credits;

    constructor(address owner, uint256 supply) {
        credits[owner] = supply;
    }

    function balanceOf(address account) external view returns (uint256) {
        return credits[account];
    }

    function transfer(address recipient, uint256 amount) external returns (bool) {
        require(credits[msg.sender] >= amount);
        if (recipient != msg.sender) {
            credits[msg.sender] -= amount;
            credits[recipient] += amount;
        }
        return true;
    }
}
