"""Core types and data classes for AgenPay."""

from dataclasses import dataclass
from typing import Optional
from pydantic import BaseModel


@dataclass
class Network:
    """Blockchain network configuration."""
    name: str
    chain_id: int
    rpc_url: str
    usdc_address: str
    caip2: str  # CAIP-2 network identifier (e.g., "eip155:8453")


# Supported networks
NETWORKS = {
    "base": Network(
        name="Base",
        chain_id=8453,
        rpc_url="https://mainnet.base.org",
        usdc_address="0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
        caip2="eip155:8453",
    ),
    "base-sepolia": Network(
        name="Base Sepolia",
        chain_id=84532,
        rpc_url="https://sepolia.base.org",
        usdc_address="0x036CbD53842c5426634e7929541eC2318f3dCF7e",  # USDC on Base Sepolia
        caip2="eip155:84532",
    ),
    "polygon": Network(
        name="Polygon",
        chain_id=137,
        rpc_url="https://polygon-rpc.com",
        usdc_address="0x3c499c542cEF5E3811e1192ce70d8cC03d5c3359",
        caip2="eip155:137",
    ),
}


class PaymentRequirement(BaseModel):
    """x402 payment requirement returned in 402 response."""
    scheme: str = "x402"
    network: str  # CAIP-2 identifier (e.g., "eip155:8453")
    token: str  # Token contract address
    amount: str  # Amount in smallest units (wei for ETH, 6 decimals for USDC)
    recipient: str  # Recipient wallet address
    resource: str  # API resource being accessed

    def to_header(self) -> str:
        """Encode as base64 for PAYMENT-REQUIRED header."""
        import base64
        import json
        return base64.b64encode(json.dumps(self.model_dump()).encode()).decode()

    @classmethod
    def from_header(cls, header: str) -> "PaymentRequirement":
        """Decode from PAYMENT-REQUIRED header."""
        import base64
        import json
        data = json.loads(base64.b64decode(header).decode())
        return cls(**data)


class PaymentAuthorization(BaseModel):
    """EIP-3009 payment authorization signed by payer."""
    from_address: str
    to_address: str
    value: str
    valid_after: int
    valid_before: int
    nonce: str
    signature: str  # v, r, s concatenated

    def to_header(self) -> str:
        """Encode as base64 for PAYMENT-SIGNATURE header."""
        import base64
        import json
        return base64.b64encode(json.dumps(self.model_dump()).encode()).decode()

    @classmethod
    def from_header(cls, header: str) -> "PaymentAuthorization":
        """Decode from PAYMENT-SIGNATURE header."""
        import base64
        import json
        data = json.loads(base64.b64decode(header).decode())
        return cls(**data)


class PaymentConfig(BaseModel):
    """Configuration for payment-receiving server."""
    recipient_wallet: str
    network: str = "base"  # Network name from NETWORKS
    token: str = "USDC"

    @property
    def network_config(self) -> Network:
        """Get full network configuration."""
        if self.network not in NETWORKS:
            raise ValueError(f"Unknown network: {self.network}")
        return NETWORKS[self.network]
