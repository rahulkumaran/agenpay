"""AgenPay - Simple agent-to-agent payment system using HTTP 402."""

from agenpay.types import (
    PaymentRequirement,
    PaymentAuthorization,
    PaymentConfig,
    Network,
    NETWORKS,
)
from agenpay.wallet import Wallet
from agenpay.agent import Agent
from agenpay.decorators import require_payment
from agenpay.client import PaymentClient
from agenpay.payable import Service
from agenpay.limits import SpendingLimits, SpendingTracker, SpendingLimitExceeded
from agenpay.menu import Menu, ServiceInfo

# Optional Supabase support
try:
    from agenpay.storage import SupabaseStorage, SupabaseTracker, SUPABASE_SCHEMA
    _HAS_SUPABASE = True
except ImportError:
    _HAS_SUPABASE = False
    SupabaseStorage = None
    SupabaseTracker = None
    SUPABASE_SCHEMA = None

__version__ = "0.1.0"

__all__ = [
    "PaymentRequirement",
    "PaymentAuthorization",
    "PaymentConfig",
    "Network",
    "NETWORKS",
    "Wallet",
    "Agent",
    "require_payment",
    "PaymentClient",
    "Service",
    "SpendingLimits",
    "SpendingTracker",
    "SpendingLimitExceeded",
    "Menu",
    "ServiceInfo",
    "SupabaseStorage",
    "SupabaseTracker",
    "SUPABASE_SCHEMA",
]
