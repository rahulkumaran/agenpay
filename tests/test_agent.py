"""Tests for Agent class."""

import pytest
from agenpay import Agent


def test_agent_create():
    """Test creating a new agent."""
    agent = Agent.create(network="base-sepolia")
    assert agent.address.startswith("0x")
    assert len(agent.address) == 42


def test_agent_from_key():
    """Test creating agent from existing key."""
    test_key = "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"
    agent = Agent(private_key=test_key, network="base-sepolia")
    assert agent.address == "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"


def test_agent_repr():
    """Test agent string representation."""
    agent = Agent.create(network="base-sepolia")
    repr_str = repr(agent)
    assert "Agent" in repr_str
    assert agent.address in repr_str
    assert "base-sepolia" in repr_str


def test_agent_wallet_access():
    """Test accessing agent's wallet."""
    agent = Agent.create(network="base-sepolia")
    assert agent.wallet is not None
    assert agent.wallet.address == agent.address
