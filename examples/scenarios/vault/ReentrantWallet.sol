// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

interface IVault {
    function deposit() external payable;
    function withdraw(uint256 amount) external;
}

/// An actor, not part of the analyzed project: deposits, withdraws, and tries to re-enter from receive().
contract ReentrantWallet {
    IVault public immutable vault;
    uint256 public reentries;

    constructor(IVault v) { vault = v; }

    function attack() external payable {
        vault.deposit{value: msg.value}();
        vault.withdraw(msg.value);
    }

    receive() external payable {
        if (reentries < 1) {
            reentries += 1;
            try vault.withdraw(msg.value) {} catch {}
        }
    }
}
