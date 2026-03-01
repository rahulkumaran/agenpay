"""Agent class combining wallet and payment client."""

from pathlib import Path
from typing import Any, Callable, Dict, Optional, Union
import httpx

from agenpay.wallet import Wallet
from agenpay.client import PaymentClient
from agenpay.limits import SpendingLimits, SpendingTracker, SpendingLimitExceeded
from agenpay.menu import Menu, ServiceInfo


class Agent:
    """
    An autonomous agent with payment capabilities.

    Combines a self-custody wallet with an HTTP client that
    automatically handles 402 Payment Required responses.
    """

    def __init__(
        self,
        private_key: Optional[str] = None,
        network: str = "base",
        timeout: float = 30.0,
        limits: Optional[SpendingLimits] = None,
        persist_spending: Optional[str] = None,
    ):
        """
        Initialize agent.

        Args:
            private_key: Wallet private key (generates new if not provided)
            network: Network name (e.g., "base", "base-sepolia")
            timeout: HTTP request timeout
            limits: Optional spending limits
            persist_spending: Optional path to persist spending history
        """
        if private_key:
            self._wallet = Wallet(private_key, network)
        else:
            self._wallet = Wallet.create(network)

        # Set up spending tracker
        self._tracker = None
        if limits or persist_spending:
            persist_path = Path(persist_spending) if persist_spending else None
            self._tracker = SpendingTracker(persist_path=persist_path)

        self._limits = limits
        self._client = PaymentClient(
            self._wallet.private_key,
            timeout=timeout,
            limits=limits,
            tracker=self._tracker,
        )
        self._network = network
        self._services: Dict[str, Any] = {}  # Registered payable services

    @classmethod
    def create(
        cls,
        network: str = "base",
        limits: Optional[SpendingLimits] = None,
    ) -> "Agent":
        """Create a new agent with a fresh wallet."""
        return cls(private_key=None, network=network, limits=limits)

    @classmethod
    async def with_supabase(
        cls,
        private_key: Optional[str] = None,
        network: str = "base",
        supabase_url: str = None,
        supabase_key: str = None,
        limits: Optional[SpendingLimits] = None,
        agent_id: Optional[str] = None,
        timeout: float = 30.0,
    ) -> "Agent":
        """
        Create an agent with Supabase storage for transaction logging.

        Args:
            private_key: Wallet private key (generates new if not provided)
            network: Network name
            supabase_url: Supabase project URL
            supabase_key: Supabase anon/service key
            limits: Optional spending limits
            agent_id: Unique agent ID (defaults to wallet address)
            timeout: HTTP timeout

        Returns:
            Configured Agent instance
        """
        from agenpay.storage import SupabaseStorage, SupabaseTracker

        # Create wallet first to get address for agent_id
        if private_key:
            wallet = Wallet(private_key, network)
        else:
            wallet = Wallet.create(network)

        # Use wallet address as agent_id if not specified
        if agent_id is None:
            agent_id = wallet.address

        # Set up Supabase storage and tracker
        storage = SupabaseStorage(supabase_url, supabase_key)
        tracker = SupabaseTracker(agent_id, storage)
        await tracker.init()  # Load existing transactions

        # Create agent with the tracker
        agent = cls.__new__(cls)
        agent._wallet = wallet
        agent._tracker = tracker
        agent._limits = limits
        agent._network = network
        agent._client = PaymentClient(
            wallet.private_key,
            timeout=timeout,
            limits=limits,
            tracker=tracker,
        )
        agent._services = {}

        return agent

    async def get_spending_from_db(self) -> Dict[str, Any]:
        """
        Get spending summary from database (Supabase).

        Returns:
            Dict with spending by period from database
        """
        if hasattr(self._tracker, "storage"):
            return await self._tracker.storage.get_agent_summary(self._tracker.agent_id)
        return self.get_spending_summary()

    @property
    def address(self) -> str:
        """Get agent's wallet address."""
        return self._wallet.address

    @property
    def private_key(self) -> str:
        """Get agent's private key (handle with care!)."""
        return self._wallet.private_key

    @property
    def wallet(self) -> Wallet:
        """Get the agent's wallet."""
        return self._wallet

    @property
    def limits(self) -> Optional[SpendingLimits]:
        """Get agent's spending limits."""
        return self._limits

    @limits.setter
    def limits(self, value: SpendingLimits) -> None:
        """Update agent's spending limits."""
        self._limits = value
        self._client.limits = value
        if value and not self._tracker:
            self._tracker = SpendingTracker()
            self._client.tracker = self._tracker

    def get_spending_summary(self) -> Dict[str, float]:
        """
        Get summary of spending against limits.

        Returns:
            Dict with remaining budgets and amounts spent
        """
        if not self._limits or not self._tracker:
            return {"message": "No limits configured"}
        return self._tracker.get_remaining(self._limits)

    async def get_balance(self, token: str = "USDC") -> float:
        """Get agent's token balance."""
        return await self._wallet.get_balance(token)

    async def discover(self, url: str) -> Menu:
        """
        Discover services offered by another agent.

        Fetches the service menu from a provider agent so you can
        see available services and prices before deciding to pay.

        Args:
            url: Base URL of the provider agent (e.g., "http://agent:8001")

        Returns:
            Menu object with available services and prices

        Example:
            menu = await client.discover("http://provider:8001")
            print(menu)  # Shows all services and prices

            # Check if affordable
            for service in menu.services:
                if service.price <= 0.05:
                    print(f"Can afford: {service.name}")

            # Get specific service
            echo = menu.get_service("echo")
            if echo and echo.price <= max_budget:
                response = await client.post(
                    f"{menu.url}{echo.endpoint}",
                    json={"message": "hello"}
                )
        """
        base_url = url.rstrip("/")
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{base_url}/")
            response.raise_for_status()
            data = response.json()

        return Menu.from_response(base_url, data)

    async def hire(
        self,
        url: str,
        service_name: str,
        max_price: Optional[float] = None,
        **kwargs,
    ) -> httpx.Response:
        """
        Discover and call a service in one step.

        Fetches the menu, checks the price, and calls the service
        if it's within budget.

        Args:
            url: Base URL of the provider agent
            service_name: Name of the service to call
            max_price: Maximum price willing to pay (None = no limit)
            **kwargs: Arguments to pass to the service (as JSON)

        Returns:
            HTTP response from the service

        Raises:
            ValueError: If service not found or price exceeds max_price

        Example:
            response = await client.hire(
                "http://provider:8001",
                "echo",
                max_price=0.05,
                message="Hello!"
            )
        """
        menu = await self.discover(url)
        service = menu.get_service(service_name)

        if not service:
            available = [s.name for s in menu.services]
            raise ValueError(
                f"Service '{service_name}' not found. "
                f"Available: {available}"
            )

        if max_price is not None and service.price > max_price:
            raise ValueError(
                f"Service '{service_name}' costs ${service.price} {service.token}, "
                f"exceeds max_price ${max_price}"
            )

        # Call the service
        endpoint_url = f"{menu.url}{service.endpoint}"
        return await self.post(endpoint_url, json=kwargs)

    async def call(
        self,
        url: str,
        method: str = "POST",
        data: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        **kwargs,
    ) -> httpx.Response:
        """
        Call another agent's API endpoint.

        Automatically handles 402 Payment Required responses
        by signing and submitting payment.

        Args:
            url: API endpoint URL
            method: HTTP method (default: POST)
            data: Form data
            json: JSON data
            headers: Additional headers
            **kwargs: Additional httpx arguments

        Returns:
            HTTP response

        Raises:
            SpendingLimitExceeded: If payment would exceed limits
        """
        return await self._client.request(
            method=method,
            url=url,
            data=data,
            json=json,
            headers=headers,
            **kwargs,
        )

    async def get(self, url: str, **kwargs) -> httpx.Response:
        """Make GET request."""
        return await self._client.get(url, **kwargs)

    async def post(self, url: str, **kwargs) -> httpx.Response:
        """Make POST request."""
        return await self._client.post(url, **kwargs)

    async def close(self):
        """Close the agent's HTTP client."""
        await self._client.close()

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.close()

    @property
    def services(self) -> Dict[str, Any]:
        """Get registered payable services."""
        return self._services

    def add_service(
        self,
        name: str,
        handler: Callable,
        price: float,
        description: str = "",
        token: str = "USDC",
    ) -> "Agent":
        """
        Add a paid service to this agent.

        Args:
            name: Service name (becomes the endpoint: /name)
            handler: Function to call when service is invoked
            price: Price in USDC
            description: Human-readable description
            token: Token to accept (default: USDC)

        Returns:
            self (for chaining)

        Example:
            agent.add_service("analyze", my_func, price=0.05)
            agent.add_service("summarize", other_func, price=0.10)
            await agent.serve()
        """
        from agenpay.payable import Service

        if token != "USDC":
            raise ValueError(f"Unsupported token: {token}")

        service = Service(
            name=name,
            handler=handler,
            price=price,
            description=description,
            token=token,
        )
        self._services[name] = service
        return self

    def payable(
        self,
        amount: float,
        description: str = "",
        token: str = "USDC",
    ) -> Callable:
        """
        Decorator to expose a function as a paid service.

        The function signature becomes the API schema:
        - Parameters -> JSON request body
        - Return type -> JSON response

        Usage:
            @agent.payable(amount=0.05, description="Analyze text sentiment")
            async def analyze(text: str) -> dict:
                return {"sentiment": "positive"}

        Args:
            amount: Price in USDC (e.g., 0.05 for 5 cents)
            description: Human-readable description of the service
            token: Token to accept (currently only USDC supported)

        Returns:
            Decorated function (unchanged, but registered as a service)
        """
        from agenpay.payable import Service

        if token != "USDC":
            raise ValueError(f"Unsupported token: {token}")

        def decorator(func: Callable) -> Callable:
            service = Service(
                name=func.__name__,
                handler=func,
                price=amount,
                description=description or func.__doc__ or "",
                token=token,
            )
            self._services[func.__name__] = service
            return func

        return decorator

    async def serve(
        self,
        host: str = "0.0.0.0",
        port: int = 8000,
        log_level: str = "info",
    ) -> None:
        """
        Start HTTP server to accept paid requests.

        This starts a uvicorn server with auto-generated endpoints
        for all registered @agent.payable() functions.

        Auto-generated endpoints:
        - GET / - Lists all services and prices
        - GET /health - Health check
        - POST /{function_name} - Payment-gated endpoint for each service

        Args:
            host: Host to bind to (default: "0.0.0.0")
            port: Port to listen on (default: 8000)
            log_level: Uvicorn log level (default: "info")
        """
        from agenpay.payable import create_app
        import uvicorn

        if not self._services:
            raise RuntimeError("No payable services registered. Use @agent.payable() to register services.")

        app = create_app(self)

        config = uvicorn.Config(app, host=host, port=port, log_level=log_level)
        server = uvicorn.Server(config)
        await server.serve()

    def __repr__(self) -> str:
        limits_str = ""
        if self._limits:
            parts = []
            if self._limits.per_transaction:
                parts.append(f"tx<={self._limits.per_transaction}")
            if self._limits.daily:
                parts.append(f"daily<={self._limits.daily}")
            if self._limits.weekly:
                parts.append(f"weekly<={self._limits.weekly}")
            if self._limits.monthly:
                parts.append(f"monthly<={self._limits.monthly}")
            if parts:
                limits_str = f", limits=[{', '.join(parts)}]"

        return f"Agent(address={self.address}, network={self._network}{limits_str})"
