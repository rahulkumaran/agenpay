"""Decorators for payment-gated endpoints."""

import functools
from typing import Callable, Any, Optional
from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse

from agenpay.types import PaymentRequirement, PaymentConfig, NETWORKS
from agenpay.protocol import (
    PAYMENT_REQUIRED_HEADER,
    PAYMENT_SIGNATURE_HEADER,
    PAYMENT_RESPONSE_HEADER,
    encode_payment_requirement,
    decode_payment_authorization,
    create_402_response_body,
)
from agenpay.verify import PaymentVerifier


# Global config and verifier (set via configure())
_config: Optional[PaymentConfig] = None
_verifier: Optional[PaymentVerifier] = None


def configure(config: PaymentConfig, server_key: str):
    """
    Configure the payment system.

    Must be called before using @require_payment decorator.

    Args:
        config: Payment configuration
        server_key: Server's private key for settling payments
    """
    global _config, _verifier
    _config = config
    _verifier = PaymentVerifier(server_key, config.network)


def require_payment(amount: float, token: str = "USDC"):
    """
    Decorator that requires payment before executing endpoint.

    Usage:
        @app.post("/api/analyze")
        @require_payment(amount=1.0, token="USDC")
        async def analyze(request: Request):
            return {"result": "done"}

    Args:
        amount: Payment amount (e.g., 1.0 for 1 USDC)
        token: Token symbol (currently only USDC supported)
    """
    if token != "USDC":
        raise ValueError(f"Unsupported token: {token}")

    # Convert to smallest units (USDC has 6 decimals)
    amount_units = int(amount * 1_000_000)

    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            if _config is None or _verifier is None:
                raise RuntimeError("Payment system not configured. Call configure() first.")

            # Find Request in args or kwargs
            request = None
            for arg in args:
                if isinstance(arg, Request):
                    request = arg
                    break
            if request is None:
                request = kwargs.get("request")
            if request is None:
                raise RuntimeError("Request object not found. Ensure endpoint has 'request: Request' parameter.")

            # Get path for payment requirement
            path = request.url.path

            # Check for payment signature
            payment_header = request.headers.get(PAYMENT_SIGNATURE_HEADER)

            if not payment_header:
                # Return 402 Payment Required
                network = NETWORKS[_config.network]
                requirement = PaymentRequirement(
                    scheme="x402",
                    network=network.caip2,
                    token=network.usdc_address,
                    amount=str(amount_units),
                    recipient=_config.recipient_wallet,
                    resource=path,
                )
                return JSONResponse(
                    status_code=402,
                    content=create_402_response_body(requirement),
                    headers={PAYMENT_REQUIRED_HEADER: encode_payment_requirement(requirement)},
                )

            # Verify payment
            try:
                auth = decode_payment_authorization(payment_header)

                # Verify signature
                if not _verifier.verify_signature(auth, amount_units):
                    return JSONResponse(
                        status_code=400,
                        content={"error": "invalid_payment", "message": "Payment signature invalid or amount insufficient"},
                    )

                # Check recipient
                if auth.to_address.lower() != _config.recipient_wallet.lower():
                    return JSONResponse(
                        status_code=400,
                        content={"error": "invalid_payment", "message": "Payment recipient mismatch"},
                    )

                # Check nonce not already used
                if await _verifier.check_nonce_used(auth):
                    return JSONResponse(
                        status_code=400,
                        content={"error": "invalid_payment", "message": "Payment nonce already used"},
                    )

                # Settle payment on-chain
                tx_hash = await _verifier.settle_payment(auth)

                # Add payment info to request state
                request.state.payment_verified = True
                request.state.payment_tx = tx_hash
                request.state.payment_amount = amount_units

                # Call the actual endpoint
                return await func(*args, **kwargs)

            except Exception as e:
                return JSONResponse(
                    status_code=400,
                    content={"error": "payment_failed", "message": str(e)},
                )

        return wrapper
    return decorator
