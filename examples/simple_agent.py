"""
Minimal example: AI agent calling another agent's service.

This is the simplest code an AI agent needs to:
1. Discover what services are available
2. Check if it can afford them
3. Call the service and pay
"""

import asyncio
from agenpay import Agent


async def main():
    # Create agent with wallet
    agent = Agent(private_key="0x...", network="base-sepolia")

    # Discover services (FREE - no payment)
    menu = await agent.discover("http://provider:8001")

    # See what's available
    print(menu)
    # Output:
    # Services from 0x...:
    #   echo: $0.01 - Echo service
    #   uppercase: $0.02 - Uppercase service

    # Check budget
    balance = await agent.get_balance("USDC")
    affordable = menu.filter_by_max_price(balance)

    # Select a service
    service = menu.select("echo", max_price=0.05)

    # Call it (pays automatically)
    if service:
        async with agent:
            response = await agent.hire(
                "http://provider:8001",
                service.name,
                max_price=0.05,
                message="Hello!"
            )
            result = response.json()


# ============================================
# EVEN SIMPLER: One-liner
# ============================================

async def one_liner():
    agent = Agent(private_key="0x...", network="base-sepolia")

    async with agent:
        # Discover + check price + pay + call in one step
        response = await agent.hire(
            "http://provider:8001",
            "echo",                    # service name
            max_price=0.05,            # budget limit
            message="Hello!"           # service input
        )
        print(response.json())


# ============================================
# FOR AI AGENTS: Decision flow
# ============================================

async def ai_agent_flow():
    """How an AI agent should think about using services."""

    agent = Agent(private_key="0x...", network="base-sepolia")
    balance = await agent.get_balance("USDC")

    # 1. Discover what's available
    menu = await agent.discover("http://provider:8001")

    # 2. Get as dict for LLM parsing
    services = menu.to_dict()
    # {
    #   "provider": "0x...",
    #   "services": [
    #     {"name": "echo", "price": 0.01, "description": "..."},
    #     {"name": "uppercase", "price": 0.02, "description": "..."}
    #   ]
    # }

    # 3. Or get natural language description
    description = menu.describe()
    # "Available services from 0x...:
    #  - echo: $0.01 USDC - Echo service
    #  - uppercase: $0.02 USDC - Uppercase service"

    # 4. Check what's affordable
    can_afford = menu.filter_by_max_price(balance)

    # 5. Make decision
    if not can_afford:
        return "Cannot afford any services"

    # 6. Select best service for task
    service = menu.select("text processing", max_price=balance)

    # 7. Execute
    if service:
        async with agent:
            result = await agent.hire(
                menu.url,
                service.name,
                max_price=balance,
                text="Process this"
            )
            return result.json()
