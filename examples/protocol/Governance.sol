// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

import "./Staking.sol";

contract Governance {
    struct Proposal { string title; uint256 yes; uint256 no; uint256 end; bool executed; }
    Staking public immutable staking;
    Proposal[] public proposals;
    mapping(uint256 => mapping(address => bool)) public voted;

    event Proposed(uint256 indexed id, string title);
    event Voted(uint256 indexed id, address indexed voter, bool support, uint256 weight);

    constructor(Staking s) { staking = s; }

    function propose(string calldata title) external returns (uint256 id) {
        require(staking.staked(msg.sender) > 0, "no stake");
        proposals.push(Proposal(title, 0, 0, block.timestamp + 3 days, false));
        id = proposals.length - 1;
        emit Proposed(id, title);
    }

    function vote(uint256 id, bool support) external {
        Proposal storage p = proposals[id];
        require(block.timestamp < p.end, "ended");
        require(!voted[id][msg.sender], "voted");
        uint256 w = staking.staked(msg.sender);
        voted[id][msg.sender] = true;
        if (support) p.yes += w; else p.no += w;
        emit Voted(id, msg.sender, support, w);
    }

    function execute(uint256 id) external {
        Proposal storage p = proposals[id];
        require(block.timestamp >= p.end && !p.executed, "not ready");
        p.executed = true;
    }
}
