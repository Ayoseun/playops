// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "./IToken.sol";

contract Staking {
    IToken public immutable token;
    address public owner;
    uint256 public rewardRate;
    uint256 public totalStaked;
    mapping(address => uint256) public staked;
    mapping(address => uint256) public lastClaim;

    event Staked(address indexed user, uint256 amount);
    event Withdrawn(address indexed user, uint256 amount);
    event Claimed(address indexed user, uint256 reward);

    modifier onlyOwner() { require(msg.sender == owner, "not owner"); _; }

    constructor(IToken t, uint256 rate) { token = t; owner = msg.sender; rewardRate = rate; }

    function stake(uint256 amount) external {
        _settle(msg.sender);
        token.transferFrom(msg.sender, address(this), amount);
        staked[msg.sender] += amount;
        totalStaked += amount;
        emit Staked(msg.sender, amount);
    }

    function withdraw(uint256 amount) external {
        require(staked[msg.sender] >= amount, "staked");
        _settle(msg.sender);
        staked[msg.sender] -= amount;
        totalStaked -= amount;
        token.transfer(msg.sender, amount);
        emit Withdrawn(msg.sender, amount);
    }

    function claim() external {
        _settle(msg.sender);
    }

    function pending(address user) public view returns (uint256) {
        return staked[user] * rewardRate * (block.timestamp - lastClaim[user]) / 1e18;
    }

    function setRate(uint256 r) external onlyOwner { rewardRate = r; }

    function _settle(address user) internal {
        uint256 r = pending(user);
        lastClaim[user] = block.timestamp;
        if (r > 0) { token.mint(user, r); emit Claimed(user, r); }
    }
}
