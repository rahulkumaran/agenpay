"""HTTP client that handles 402 Payment Required responses using x402."""

import os
from typing import Optional

import httpx
from eth_account import Account

from x402 import x402Client
from x402.http import x402HTTPClient
from x402.http.clients import x402HttpxClient
from x402.mechanisms.evm import EthAccountSigner
from x402.mechanisms.evm.exact.register import register_exact_evm_client

from agenpay.limits import SpendingLimits, SpendingTracker, SpendingLimitExceeded


class PaymentClient:
    """HTTP client that automatically handles 402 payment flows using x402."""

    def __init__(
        self,
        private_key: str,
        timeout: float = 30.0,
        limits: Optional[SpendingLimits] = None,
        tracker: Optional[SpendingTracker] = None,
    ):
        """
        Initialize payment client.

        Args:
            private_key: Wallet private key for signing payments
            timeout: Request timeout in seconds
            limits: Optional spending limits
            tracker: Optional spending tracker
        """
        if not private_key.startswith("0x"):
            private_key = "0x" + private_key

        # Set up x402 client with EVM signer
        self._x402_client = x402Client()
        self._account = Account.from_key(private_key)
        self._signer = EthAccountSigner(self._account)
        register_exact_evm_client(self._x402_client, self._signer)

        self._http_client = x402HTTPClient(self._x402_client)
        self._timeout = timeout
        self._httpx_client: Optional[x402HttpxClient] = None

        self.limits = limits
        if limits and not tracker:
            self.tracker = SpendingTracker()
        else:
            self.tracker = tracker

    @property
    def address(self) -> str:
        """Get wallet address."""
        return self._account.address

    async def _get_client(self) -> x402HttpxClient:
        """Get or create the httpx client."""
        if self._httpx_client is None:
            self._httpx_client = x402HttpxClient(
                self._x402_client,
                timeout=self._timeout,
            )
        return self._httpx_client

    async def request(
        self,
        method: str,
        url: str,
        **kwargs,
    ) -> httpx.Response:
        """
        Make HTTP request, automatically handling 402 responses.

        The x402 client handles:
        - Detecting 402 Payment Required responses
        - Signing payment authorizations
        - Retrying with payment header
        - Settlement via facilitator

        Args:
            method: HTTP method
            url: Request URL
            **kwargs: Additional arguments passed to httpx

        Returns:
            HTTP response (after payment if required)
        """
        client = await self._get_client()

        # x402HttpxClient automatically handles 402 responses
        response = await client.request(method, url, **kwargs)

        # Track payment if successful
        if response.status_code == 200:
            settle_response = self._http_client.get_payment_settle_response(
                lambda name: response.headers.get(name)
            )
            if settle_response and self.tracker:
                # Record the payment
                tx_hash = getattr(settle_response, 'transaction_hash', 'unknown')
                # Note: We'd need to extract amount from the settle response
                # For now, just log that a payment occurred
                pass

        return response

    async def get(self, url: str, **kwargs) -> httpx.Response:
        """Make GET request with automatic payment handling."""
        return await self.request("GET", url, **kwargs)

    async def post(self, url: str, **kwargs) -> httpx.Response:
        """Make POST request with automatic payment handling."""
        return await self.request("POST", url, **kwargs)

    async def put(self, url: str, **kwargs) -> httpx.Response:
        """Make PUT request with automatic payment handling."""
        return await self.request("PUT", url, **kwargs)

    async def delete(self, url: str, **kwargs) -> httpx.Response:
        """Make DELETE request with automatic payment handling."""
        return await self.request("DELETE", url, **kwargs)

    async def close(self):
        """Close the HTTP client."""
        if self._httpx_client:
            await self._httpx_client.aclose()
            self._httpx_client = None

    async def __aenter__(self):
        await self._get_client()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()
