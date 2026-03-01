"""
Example: Agent-to-Agent Service Discovery

Shows how one agent can discover services from another agent
before deciding to pay.

Usage:
    # Terminal 1: Start provider
    export PROVIDER_KEY="0x..."
    python test_step2_provider.py

    # Terminal 2: Run this discovery example
    python examples/agent_discovery.py
"""

import asyncio
from agenpay import Agent


async def main():
    # Create a client agent (doesn't need funds for discovery)
    client = Agent.create(network="base-sepolia")
    print(f"Client agent: {client.address}\n")

    # Provider URL
    provider_url = "http://localhost:8001"

    # ============================================
    # Step 1: Discover available services (FREE)
    # ============================================
    print("Discovering services...")
    menu = await client.discover(provider_url)

    # Print the full menu
    print(menu)
    print()

    # ============================================
    # Step 2: Inspect services programmatically
    # ============================================
    print("=== Programmatic Inspection ===")
    print(f"Provider address: {menu.agent_address}")
    print(f"Number of services: {len(menu.services)}")
    print()

    # List all services with details
    for service in menu.services:
        print(f"Service: {service.name}")
        print(f"  Endpoint: {service.endpoint}")
        print(f"  Price: ${service.price} {service.token}")
        print(f"  Description: {service.description}")
        print()

    # ============================================
    # Step 3: Filter by budget
    # ============================================
    max_budget = 0.015  # 1.5 cents
    print(f"=== Services within ${max_budget} budget ===")
    affordable = menu.filter_by_max_price(max_budget)
    for service in affordable:
        print(f"  - {service.name}: ${service.price}")
    print()

    # ============================================
    # Step 4: Get cheapest service
    # ============================================
    cheapest = menu.cheapest()
    if cheapest:
        print(f"Cheapest service: {cheapest.name} at ${cheapest.price}")
    print()

    # ============================================
    # Step 5: Calculate total cost for multiple services
    # ============================================
    total = menu.total_cost("echo", "uppercase")
    print(f"Total cost for echo + uppercase: ${total}")
    print()

    # ============================================
    # Step 6: Decision logic for an AI agent
    # ============================================
    print("=== Agent Decision Logic ===")

    # Example: Agent has a task and budget
    task = "echo a message"
    budget = 0.05

    # Find suitable service
    echo_service = menu.get_service("echo")
    if echo_service:
        if echo_service.price <= budget:
            print(f"Decision: PROCEED with '{echo_service.name}'")
            print(f"  Cost: ${echo_service.price} (within ${budget} budget)")
            print(f"  Endpoint: {menu.url}{echo_service.endpoint}")

            # To actually call (requires funded wallet):
            # response = await client.post(
            #     f"{menu.url}{echo_service.endpoint}",
            #     json={"message": "Hello from agent!"}
            # )
        else:
            print(f"Decision: SKIP - ${echo_service.price} exceeds ${budget} budget")
    else:
        print("Decision: Service not found")

    print()

    # ============================================
    # Step 7: Use hire() for one-step discovery + call
    # ============================================
    print("=== Using hire() (one-step) ===")
    print("""
To call a service with budget check in one step:

    response = await client.hire(
        "http://localhost:8001",
        "echo",
        max_price=0.05,  # Will fail if price exceeds this
        message="Hello!"  # Service arguments
    )

This automatically:
1. Discovers the menu
2. Checks if service exists
3. Validates price against max_price
4. Calls the service with payment
""")


if __name__ == "__main__":
    asyncio.run(main())
