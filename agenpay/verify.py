"""On-chain payment verification and settlement."""

from web3 import Web3
from eth_account.messages import encode_typed_data
from eth_account import Account

from agenpay.types import PaymentAuthorization, Network, NETWORKS


# EIP-3009 TransferWithAuthorization ABI
TRANSFER_WITH_AUTH_ABI = [
    {
        "inputs": [
            {"name": "from", "type": "address"},
            {"name": "to", "type": "address"},
            {"name": "value", "type": "uint256"},
            {"name": "validAfter", "type": "uint256"},
            {"name": "validBefore", "type": "uint256"},
            {"name": "nonce", "type": "bytes32"},
            {"name": "v", "type": "uint8"},
            {"name": "r", "type": "bytes32"},
            {"name": "s", "type": "bytes32"},
        ],
        "name": "transferWithAuthorization",
        "outputs": [],
        "stateMutability": "nonpayable",
        "type": "function",
    },
    {
        "inputs": [{"name": "authorizer", "type": "address"}, {"name": "nonce", "type": "bytes32"}],
        "name": "authorizationState",
        "outputs": [{"name": "", "type": "bool"}],
        "stateMutability": "view",
        "type": "function",
    },
]


class PaymentVerifier:
    """Verifies and settles EIP-3009 payment authorizations on-chain."""

    def __init__(self, private_key: str, network: str = "base"):
        """
        Initialize verifier with server wallet.

        Args:
            private_key: Server's private key (used to submit transactions)
            network: Network name
        """
        if not private_key.startswith("0x"):
            private_key = "0x" + private_key
        self._private_key = private_key
        self._account = Account.from_key(private_key)
        self._network = NETWORKS[network]
        self._w3 = Web3(Web3.HTTPProvider(self._network.rpc_url))
        self._usdc = self._w3.eth.contract(
            address=Web3.to_checksum_address(self._network.usdc_address),
            abi=TRANSFER_WITH_AUTH_ABI,
        )

    def verify_signature(self, auth: PaymentAuthorization, expected_amount: int) -> bool:
        """
        Verify payment authorization signature off-chain.

        Args:
            auth: Payment authorization to verify
            expected_amount: Expected payment amount

        Returns:
            True if signature is valid and amount matches
        """
        # Check amount
        if int(auth.value) < expected_amount:
            return False

        # Reconstruct typed data and recover signer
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
                "from": auth.from_address,
                "to": auth.to_address,
                "value": int(auth.value),
                "validAfter": auth.valid_after,
                "validBefore": auth.valid_before,
                "nonce": bytes.fromhex(auth.nonce[2:]) if auth.nonce.startswith("0x") else bytes.fromhex(auth.nonce),
            },
        }

        signable = encode_typed_data(full_message=typed_data)
        signature = bytes.fromhex(auth.signature[2:] if auth.signature.startswith("0x") else auth.signature)
        recovered = Account.recover_message(signable, signature=signature)

        return recovered.lower() == auth.from_address.lower()

    async def check_nonce_used(self, auth: PaymentAuthorization) -> bool:
        """Check if authorization nonce has already been used."""
        nonce_bytes = bytes.fromhex(auth.nonce[2:] if auth.nonce.startswith("0x") else auth.nonce)
        return self._usdc.functions.authorizationState(
            Web3.to_checksum_address(auth.from_address),
            nonce_bytes
        ).call()

    async def settle_payment(self, auth: PaymentAuthorization) -> str:
        """
        Submit payment authorization to blockchain.

        Args:
            auth: Verified payment authorization

        Returns:
            Transaction hash

        Raises:
            Exception: If transaction fails
        """
        # Parse signature into v, r, s
        sig = bytes.fromhex(auth.signature[2:] if auth.signature.startswith("0x") else auth.signature)
        r = sig[:32]
        s = sig[32:64]
        v = sig[64]
        if v < 27:
            v += 27

        nonce_bytes = bytes.fromhex(auth.nonce[2:] if auth.nonce.startswith("0x") else auth.nonce)

        # Build transaction
        tx = self._usdc.functions.transferWithAuthorization(
            Web3.to_checksum_address(auth.from_address),
            Web3.to_checksum_address(auth.to_address),
            int(auth.value),
            auth.valid_after,
            auth.valid_before,
            nonce_bytes,
            v,
            r,
            s,
        ).build_transaction({
            "from": self._account.address,
            "nonce": self._w3.eth.get_transaction_count(self._account.address),
            "gas": 100000,
            "maxFeePerGas": self._w3.eth.gas_price * 2,
            "maxPriorityFeePerGas": self._w3.eth.max_priority_fee,
        })

        # Sign and send
        signed = self._w3.eth.account.sign_transaction(tx, self._private_key)
        tx_hash = self._w3.eth.send_raw_transaction(signed.raw_transaction)

        # Wait for confirmation
        receipt = self._w3.eth.wait_for_transaction_receipt(tx_hash)
        if receipt["status"] != 1:
            raise Exception(f"Transaction failed: {tx_hash.hex()}")

        return tx_hash.hex()
