"""Payable decorator and service registry using x402."""

import inspect
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional, TYPE_CHECKING

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, create_model

from x402.http import FacilitatorConfig, HTTPFacilitatorClient, PaymentOption
from x402.http.middleware.fastapi import PaymentMiddlewareASGI
from x402.http.types import RouteConfig
from x402.mechanisms.evm.exact import ExactEvmServerScheme
from x402.server import x402ResourceServer

if TYPE_CHECKING:
    from agenpay.agent import Agent


# Network to x402 network identifier mapping
NETWORK_MAP = {
    "base": "eip155:8453",
    "base-sepolia": "eip155:84532",
    "polygon": "eip155:137",
}

# Default facilitator (handles payment settlement)
DEFAULT_FACILITATOR_URL = "https://x402.org/facilitator"


@dataclass
class Service:
    """A paid service exposed by an agent."""

    name: str
    handler: Callable
    price: float  # Price in USD
    description: str = ""
    token: str = "USDC"

    def get_price_string(self) -> str:
        """Get price as string for x402 (e.g., '$0.01')."""
        return f"${self.price}"

    def get_request_model(self) -> type:
        """Generate a Pydantic model from the function signature."""
        sig = inspect.signature(self.handler)
        fields = {}

        for param_name, param in sig.parameters.items():
            if param_name in ("self", "request"):
                continue

            annotation = param.annotation if param.annotation != inspect.Parameter.empty else Any

            if param.default != inspect.Parameter.empty:
                fields[param_name] = (annotation, param.default)
            else:
                fields[param_name] = (annotation, ...)

        model_name = f"{self.name.title().replace('_', '')}Request"
        return create_model(model_name, **fields)

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for service discovery."""
        return {
            "name": self.name,
            "endpoint": f"/{self.name}",
            "method": "POST",
            "price": f"${self.price} {self.token}",
            "description": self.description or self.handler.__doc__ or "",
        }


def create_app(
    agent: "Agent",
    facilitator_url: str = DEFAULT_FACILITATOR_URL,
) -> FastAPI:
    """
    Create a FastAPI app from an agent's registered services using x402.

    Args:
        agent: Agent with registered payable services
        facilitator_url: URL of the x402 facilitator service

    Returns:
        FastAPI application with payment-gated endpoints
    """
    app = FastAPI(
        title=f"Agent {agent.address[:10]}...",
        description="Payable agent services powered by x402",
    )

    # Get x402 network identifier
    x402_network = NETWORK_MAP.get(agent._network)
    if not x402_network:
        raise ValueError(f"Unsupported network: {agent._network}")

    # Create facilitator client
    facilitator = HTTPFacilitatorClient(
        FacilitatorConfig(url=facilitator_url)
    )

    # Create resource server and register EVM scheme
    server = x402ResourceServer(facilitator)
    server.register(x402_network, ExactEvmServerScheme())

    # Build routes config for x402 middleware
    routes: Dict[str, RouteConfig] = {}

    for service_name, service in agent._services.items():
        route_key = f"POST /{service_name}"
        routes[route_key] = RouteConfig(
            accepts=[
                PaymentOption(
                    scheme="exact",
                    pay_to=agent.address,
                    price=service.get_price_string(),
                    network=x402_network,
                ),
            ],
            mime_type="application/json",
            description=service.description or service.name,
        )

    # Add x402 payment middleware
    app.add_middleware(PaymentMiddlewareASGI, routes=routes, server=server)

    # Add CORS middleware AFTER payment middleware (so it wraps it)
    # In Starlette, last added = outermost = processes response last
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["payment-required", "x-payment-response"],
    )

    # Service discovery endpoint (free)
    @app.get("/")
    async def list_services():
        """List all available paid services."""
        return {
            "agent": agent.address,
            "network": agent._network,
            "x402_network": x402_network,
            "services": [service.to_dict() for service in agent._services.values()],
        }

    # Health check endpoint (free)
    @app.get("/health")
    async def health_check():
        """Health check endpoint."""
        return {"status": "healthy", "agent": agent.address}

    # Create endpoints for each service
    for service_name, service in agent._services.items():
        _create_service_endpoint(app, service)

    return app


def _create_service_endpoint(app: FastAPI, service: Service) -> None:
    """Create an endpoint for a service."""

    request_model = service.get_request_model()

    async def endpoint(body: request_model = None):
        # Parse request body
        if body is not None:
            kwargs = body.model_dump()
        else:
            kwargs = {}

        # Call handler
        if inspect.iscoroutinefunction(service.handler):
            result = await service.handler(**kwargs)
        else:
            result = service.handler(**kwargs)

        return JSONResponse(content=result)

    # Set function metadata
    endpoint.__name__ = service.name
    endpoint.__doc__ = service.description or service.handler.__doc__

    # Register with FastAPI
    app.post(
        f"/{service.name}",
        summary=service.name,
        description=service.description,
    )(endpoint)
