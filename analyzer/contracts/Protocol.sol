// SPDX-License-Identifier: MIT
pragma solidity ^0.8.20;

interface IToken {
    function transfer(address to, uint256 amount) external returns (bool);
    function transferFrom(address from, address to, uint256 amount) external returns (bool);
    function mint(address to, uint256 amount) external;
}

contract Token {
    string public constant name = "Play Token";
    uint8 public constant decimals = 18;
    address public owner;
    uint256 public totalSupply;
    mapping(address => uint256) public balanceOf;
    mapping(address => mapping(address => uint256)) public allowance;

    event Transfer(address indexed from, address indexed to, uint256 amount);
    event Approval(address indexed owner, address indexed spender, uint256 amount);

    modifier onlyOwner() { require(msg.sender == owner, "not owner"); _; }

    constructor() { owner = msg.sender; }

    function transfer(address to, uint256 amount) external returns (bool) {
        _move(msg.sender, to, amount);
        return true;
    }

    function approve(address spender, uint256 amount) external returns (bool) {
        allowance[msg.sender][spender] = amount;
        emit Approval(msg.sender, spender, amount);
        return true;
    }

    function transferFrom(address from, address to, uint256 amount) external returns (bool) {
        uint256 a = allowance[from][msg.sender];
        require(a >= amount, "allowance");
        allowance[from][msg.sender] = a - amount;
        _move(from, to, amount);
        return true;
    }

    function mint(address to, uint256 amount) external onlyOwner {
        totalSupply += amount;
        balanceOf[to] += amount;
        emit Transfer(address(0), to, amount);
    }

    function _move(address from, address to, uint256 amount) internal {
        require(balanceOf[from] >= amount, "balance");
        balanceOf[from] -= amount;
        balanceOf[to] += amount;
        emit Transfer(from, to, amount);
    }
}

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
