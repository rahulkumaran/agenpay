"""x402 protocol encoding/decoding utilities."""

import base64
import json
from typing import Any, Dict

from agenpay.types import PaymentRequirement, PaymentAuthorization


# HTTP headers for x402 protocol
PAYMENT_REQUIRED_HEADER = "X-Payment-Required"
PAYMENT_SIGNATURE_HEADER = "X-Payment-Signature"
PAYMENT_RESPONSE_HEADER = "X-Payment-Response"


def encode_payment_requirement(requirement: PaymentRequirement) -> str:
    """Encode payment requirement for HTTP header."""
    return base64.b64encode(
        json.dumps(requirement.model_dump()).encode()
    ).decode()


def decode_payment_requirement(header: str) -> PaymentRequirement:
    """Decode payment requirement from HTTP header."""
    data = json.loads(base64.b64decode(header).decode())
    return PaymentRequirement(**data)


def encode_payment_authorization(auth: PaymentAuthorization) -> str:
    """Encode payment authorization for HTTP header."""
    return base64.b64encode(
        json.dumps(auth.model_dump()).encode()
    ).decode()


def decode_payment_authorization(header: str) -> PaymentAuthorization:
    """Decode payment authorization from HTTP header."""
    data = json.loads(base64.b64decode(header).decode())
    return PaymentAuthorization(**data)


def create_402_response_body(requirement: PaymentRequirement) -> Dict[str, Any]:
    """Create JSON body for 402 response."""
    return {
        "error": "payment_required",
        "message": f"Payment of {int(requirement.amount) / 1_000_000} USDC required",
        "payment": requirement.model_dump(),
    }
