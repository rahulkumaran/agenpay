"""Tests for wallet functionality."""

import pytest
from agenpay.wallet import Wallet
from agenpay.types import NETWORKS


def test_wallet_create():
    """Test creating a new wallet."""
    wallet = Wallet.create(network="base-sepolia")
    assert wallet.address.startswith("0x")
    assert len(wallet.address) == 42
    assert wallet.private_key.startswith("0x")
    assert len(wallet.private_key) == 66


def test_wallet_from_key():
    """Test creating wallet from existing key."""
    # Known test key (DO NOT USE IN PRODUCTION)
    test_key = "0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"
    wallet = Wallet(test_key, network="base-sepolia")
    assert wallet.address == "0xf39Fd6e51aad88F6F4ce6aB8827279cffFb92266"


def test_wallet_network():
    """Test wallet network configuration."""
    wallet = Wallet.create(network="base-sepolia")
    assert wallet.network.chain_id == 84532
    assert wallet.network.name == "Base Sepolia"


def test_sign_payment_authorization():
    """Test signing a payment authorization."""
    wallet = Wallet.create(network="base-sepolia")

    auth = wallet.sign_payment_authorization(
        to_address="0x70997970C51812dc3A010C7d01b50e0d17dc79C8",
        amount=1_000_000,  # 1 USDC
    )

    assert auth.from_address == wallet.address
    assert auth.to_address == "0x70997970C51812dc3A010C7d01b50e0d17dc79C8"
    assert auth.value == "1000000"
    assert auth.signature.startswith("0x") or len(auth.signature) == 130


def test_payment_authorization_encoding():
    """Test encoding/decoding payment authorization."""
    wallet = Wallet.create(network="base-sepolia")

    auth = wallet.sign_payment_authorization(
        to_address="0x70997970C51812dc3A010C7d01b50e0d17dc79C8",
        amount=1_000_000,
    )

    # Encode to header
    encoded = auth.to_header()
    assert isinstance(encoded, str)

    # Decode back
    from agenpay.types import PaymentAuthorization
    decoded = PaymentAuthorization.from_header(encoded)

    assert decoded.from_address == auth.from_address
    assert decoded.to_address == auth.to_address
    assert decoded.value == auth.value
    assert decoded.signature == auth.signature
