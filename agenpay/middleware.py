"""FastAPI middleware for payment-gated endpoints."""

from fastapi import Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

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


class PaymentMiddleware(BaseHTTPMiddleware):
    """
    Middleware that verifies payments for configured endpoints.

    Usage:
        config = PaymentConfig(recipient_wallet="0x...", network="base")
        app.add_middleware(PaymentMiddleware, config=config, server_key="0x...")
    """

    def __init__(self, app, config: PaymentConfig, server_key: str):
        super().__init__(app)
        self.config = config
        self.verifier = PaymentVerifier(server_key, config.network)
        self._payment_routes = {}  # type: Dict[str, int]  # path -> amount in smallest units

    def require_payment(self, path: str, amount: float):
        """Register a path as requiring payment."""
        # Convert to smallest units (USDC has 6 decimals)
        self._payment_routes[path] = int(amount * 1_000_000)

    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        # Check if this path requires payment
        if path not in self._payment_routes:
            return await call_next(request)

        required_amount = self._payment_routes[path]

        # Check for payment signature
        payment_header = request.headers.get(PAYMENT_SIGNATURE_HEADER)

        if not payment_header:
            # Return 402 Payment Required
            network = NETWORKS[self.config.network]
            requirement = PaymentRequirement(
                scheme="x402",
                network=network.caip2,
                token=network.usdc_address,
                amount=str(required_amount),
                recipient=self.config.recipient_wallet,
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
            if not self.verifier.verify_signature(auth, required_amount):
                return JSONResponse(
                    status_code=400,
                    content={"error": "invalid_payment", "message": "Payment signature invalid or amount insufficient"},
                )

            # Check recipient
            if auth.to_address.lower() != self.config.recipient_wallet.lower():
                return JSONResponse(
                    status_code=400,
                    content={"error": "invalid_payment", "message": "Payment recipient mismatch"},
                )

            # Check nonce not already used
            if await self.verifier.check_nonce_used(auth):
                return JSONResponse(
                    status_code=400,
                    content={"error": "invalid_payment", "message": "Payment nonce already used"},
                )

            # Settle payment on-chain
            tx_hash = await self.verifier.settle_payment(auth)

            # Add payment info to request state for the endpoint
            request.state.payment_verified = True
            request.state.payment_tx = tx_hash
            request.state.payment_amount = required_amount

            # Process request
            response = await call_next(request)

            # Add payment response header
            response.headers[PAYMENT_RESPONSE_HEADER] = tx_hash
            return response

        except Exception as e:
            return JSONResponse(
                status_code=400,
                content={"error": "payment_failed", "message": str(e)},
            )
