"""Tests for type definitions."""

import pytest
from agenpay.types import PaymentRequirement, PaymentConfig, NETWORKS


def test_payment_requirement():
    """Test PaymentRequirement creation and encoding."""
    req = PaymentRequirement(
        scheme="x402",
        network="eip155:84532",
        token="0x036CbD53842c5426634e7929541eC2318f3dCF7e",
        amount="1000000",
        recipient="0x70997970C51812dc3A010C7d01b50e0d17dc79C8",
        resource="/api/analyze",
    )

    assert req.scheme == "x402"
    assert req.amount == "1000000"


def test_payment_requirement_encoding():
    """Test encoding/decoding payment requirement."""
    req = PaymentRequirement(
        scheme="x402",
        network="eip155:84532",
        token="0x036CbD53842c5426634e7929541eC2318f3dCF7e",
        amount="1000000",
        recipient="0x70997970C51812dc3A010C7d01b50e0d17dc79C8",
        resource="/api/analyze",
    )

    # Encode
    encoded = req.to_header()
    assert isinstance(encoded, str)

    # Decode
    decoded = PaymentRequirement.from_header(encoded)
    assert decoded.scheme == req.scheme
    assert decoded.network == req.network
    assert decoded.amount == req.amount
    assert decoded.recipient == req.recipient


def test_networks():
    """Test network configurations."""
    assert "base" in NETWORKS
    assert "base-sepolia" in NETWORKS
    assert "polygon" in NETWORKS

    base = NETWORKS["base"]
    assert base.chain_id == 8453
    assert base.caip2 == "eip155:8453"


def test_payment_config():
    """Test PaymentConfig."""
    config = PaymentConfig(
        recipient_wallet="0x70997970C51812dc3A010C7d01b50e0d17dc79C8",
        network="base-sepolia",
    )

    assert config.network_config.chain_id == 84532
    assert config.token == "USDC"
