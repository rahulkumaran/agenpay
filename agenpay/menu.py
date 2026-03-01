"""Service menu for agent-to-agent discovery."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ServiceInfo:
    """Information about a single service offered by an agent."""

    name: str
    endpoint: str
    method: str
    price: float
    token: str
    description: str

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ServiceInfo":
        """Parse service info from API response."""
        # Parse price like "$0.01 USDC" -> (0.01, "USDC")
        price_str = data.get("price", "$0 USDC")
        parts = price_str.replace("$", "").split()
        price = float(parts[0]) if parts else 0.0
        token = parts[1] if len(parts) > 1 else "USDC"

        return cls(
            name=data.get("name", ""),
            endpoint=data.get("endpoint", ""),
            method=data.get("method", "POST"),
            price=price,
            token=token,
            description=data.get("description", ""),
        )

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for easy parsing."""
        return {
            "name": self.name,
            "price": self.price,
            "token": self.token,
            "description": self.description,
        }

    def __str__(self) -> str:
        return f"{self.name}: ${self.price} - {self.description}"


@dataclass
class Menu:
    """
    Service menu from a provider agent.

    Allows calling agents to discover available services
    and their prices before deciding to pay.
    """

    url: str
    agent_address: str
    network: str
    x402_network: str
    services: List[ServiceInfo] = field(default_factory=list)

    @classmethod
    def from_response(cls, url: str, data: Dict[str, Any]) -> "Menu":
        """Parse menu from provider's / endpoint response."""
        services = [
            ServiceInfo.from_dict(s)
            for s in data.get("services", [])
        ]

        return cls(
            url=url.rstrip("/"),
            agent_address=data.get("agent", ""),
            network=data.get("network", ""),
            x402_network=data.get("x402_network", ""),
            services=services,
        )

    def get_service(self, name: str) -> Optional[ServiceInfo]:
        """Get a specific service by name."""
        for service in self.services:
            if service.name == name:
                return service
        return None

    def filter_by_max_price(self, max_price: float) -> List[ServiceInfo]:
        """Get services within a price budget."""
        return [s for s in self.services if s.price <= max_price]

    def cheapest(self) -> Optional[ServiceInfo]:
        """Get the cheapest service."""
        if not self.services:
            return None
        return min(self.services, key=lambda s: s.price)

    def total_cost(self, *service_names: str) -> float:
        """Calculate total cost for multiple services."""
        total = 0.0
        for name in service_names:
            service = self.get_service(name)
            if service:
                total += service.price
        return total

    def to_dict(self) -> Dict[str, Any]:
        """
        Convert to a simple dictionary for AI agents.

        Returns a structured format that's easy to parse:
        {
            "provider": "0x...",
            "services": [
                {"name": "echo", "price": 0.01, "description": "..."},
                ...
            ]
        }
        """
        return {
            "provider": self.agent_address,
            "network": self.network,
            "url": self.url,
            "services": [s.to_dict() for s in self.services],
        }

    def describe(self) -> str:
        """
        Get a natural language description for AI agents.

        Returns a simple, parseable description of available services.
        """
        if not self.services:
            return "No services available."

        lines = [f"Available services from {self.agent_address}:"]
        for s in self.services:
            lines.append(f"- {s.name}: ${s.price} USDC - {s.description}")
        return "\n".join(lines)

    def select(self, task: str, max_price: Optional[float] = None) -> Optional[ServiceInfo]:
        """
        Simple service selection helper.

        Args:
            task: What you want to do (matches against service names/descriptions)
            max_price: Maximum price willing to pay

        Returns:
            Best matching service within budget, or None

        Example:
            service = menu.select("echo", max_price=0.05)
            service = menu.select("uppercase")
        """
        task_lower = task.lower()

        # Filter by budget first
        candidates = self.services
        if max_price is not None:
            candidates = [s for s in candidates if s.price <= max_price]

        if not candidates:
            return None

        # Try exact name match
        for s in candidates:
            if s.name.lower() == task_lower:
                return s

        # Try partial match in name or description
        for s in candidates:
            if task_lower in s.name.lower() or task_lower in s.description.lower():
                return s

        # Return cheapest if no match
        return min(candidates, key=lambda s: s.price)

    def __str__(self) -> str:
        """Simple string format for agents."""
        lines = [f"Services from {self.agent_address}:"]
        for s in self.services:
            lines.append(f"  {s.name}: ${s.price} - {s.description}")
        return "\n".join(lines)

    def __repr__(self) -> str:
        return f"Menu({len(self.services)} services)"
