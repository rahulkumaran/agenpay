"""EVM wallet management for agents."""

from typing import Optional
import secrets
from eth_account import Account
from eth_account.messages import encode_typed_data
from web3 import Web3

from agenpay.types import Network, NETWORKS, PaymentAuthorization


class Wallet:
    """Self-custody EVM wallet for an agent."""

    def __init__(self, private_key: str, network: str = "base"):
        """
        Initialize wallet with private key.

        Args:
            private_key: Hex-encoded private key (with or without 0x prefix)
            network: Network name (e.g., "base", "base-sepolia", "polygon")
        """
        if not private_key.startswith("0x"):
            private_key = "0x" + private_key
        self._private_key = private_key
        self._account = Account.from_key(private_key)
        self._network_name = network
        self._network = NETWORKS[network]
        self._w3 = Web3(Web3.HTTPProvider(self._network.rpc_url))

    @classmethod
    def create(cls, network: str = "base") -> "Wallet":
        """Create a new wallet with random private key."""
        private_key = "0x" + secrets.token_hex(32)
        return cls(private_key, network)

    @property
    def address(self) -> str:
        """Get wallet address."""
        return self._account.address

    @property
    def private_key(self) -> str:
        """Get private key (handle with care!)."""
        return self._private_key

    @property
    def network(self) -> Network:
        """Get network configuration."""
        return self._network

    async def get_balance(self, token: str = "USDC") -> float:
        """
        Get token balance.

        Args:
            token: Token symbol (currently only USDC supported)

        Returns:
            Balance as float (e.g., 1.5 for 1.5 USDC)
        """
        if token != "USDC":
            raise ValueError(f"Unsupported token: {token}")

        # ERC-20 balanceOf ABI
        balance_of_abi = [{
            "constant": True,
            "inputs": [{"name": "_owner", "type": "address"}],
            "name": "balanceOf",
            "outputs": [{"name": "balance", "type": "uint256"}],
            "type": "function"
        }]

        contract = self._w3.eth.contract(
            address=Web3.to_checksum_address(self._network.usdc_address),
            abi=balance_of_abi
        )
        balance_wei = contract.functions.balanceOf(self.address).call()
        # USDC has 6 decimals
        return balance_wei / 1_000_000

    def sign_payment_authorization(
        self,
        to_address: str,
        amount: int,
        valid_after: int = 0,
        valid_before: int = 2**256 - 1,
        nonce: Optional[str] = None,
    ) -> PaymentAuthorization:
        """
        Sign an EIP-3009 TransferWithAuthorization.

        Args:
            to_address: Recipient address
            amount: Amount in smallest units (6 decimals for USDC)
            valid_after: Unix timestamp after which transfer is valid
            valid_before: Unix timestamp before which transfer is valid
            nonce: Random nonce (generated if not provided)

        Returns:
            Signed payment authorization
        """
        if nonce is None:
            nonce = "0x" + secrets.token_hex(32)

        # EIP-3009 typed data for TransferWithAuthorization
        typed_data = {
            "types": {
                "EIP712Domain": [
                    {"name": "name", "type": "string"},
                    {"name": "version", "type": "string"},
                    {"name": "chainId", "type": "uint256"},
                    {"name": "verifyingContract", "type": "address"},
                ],
                "TransferWithAuthorization": [
                    {"name": "from", "type": "address"},
                    {"name": "to", "type": "address"},
                    {"name": "value", "type": "uint256"},
                    {"name": "validAfter", "type": "uint256"},
                    {"name": "validBefore", "type": "uint256"},
                    {"name": "nonce", "type": "bytes32"},
                ],
            },
            "primaryType": "TransferWithAuthorization",
            "domain": {
                "name": "USD Coin",
                "version": "2",
                "chainId": self._network.chain_id,
                "verifyingContract": self._network.usdc_address,
            },
            "message": {
                "from": self.address,
                "to": Web3.to_checksum_address(to_address),
                "value": amount,
                "validAfter": valid_after,
                "validBefore": valid_before,
                "nonce": nonce if isinstance(nonce, bytes) else bytes.fromhex(nonce[2:]),
            },
        }

        # Sign the typed data
        signable = encode_typed_data(full_message=typed_data)
        signed = self._account.sign_message(signable)

        return PaymentAuthorization(
            from_address=self.address,
            to_address=Web3.to_checksum_address(to_address),
            value=str(amount),
            valid_after=valid_after,
            valid_before=valid_before,
            nonce=nonce,
            signature=signed.signature.hex(),
        )
