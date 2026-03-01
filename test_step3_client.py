"""Step 3: Client agent discovers and calls services.

Usage:
    export CLIENT_KEY="0x..."
    python test_step3_client.py
"""

import asyncio
import os
from agenpay import Agent


PROVIDER_URL = "http://localhost:8001"


async def main():
    client_key = os.environ.get("CLIENT_KEY")

    if not client_key:
        print("Set CLIENT_KEY environment variable")
        return

    client = Agent(private_key=client_key, network="base-sepolia")
    print(f"Client: {client.address}")

    balance = await client.get_balance("USDC")
    print(f"Balance: ${balance} USDC\n")

    # ========================================
    # STEP 1: Discover services (FREE)
    # ========================================
    try:
        menu = await client.discover(PROVIDER_URL)
    except Exception:
        print(f"Could not connect to {PROVIDER_URL}")
        print("Run: python test_step2_provider.py")
        return

    # Simple output for AI agents
    print(menu)
    print()

    # Or get as dict for parsing
    # data = menu.to_dict()

    # ========================================
    # STEP 2: Check budget
    # ========================================
    affordable = menu.filter_by_max_price(balance)
    print(f"Can afford: {[s.name for s in affordable]}")

    if not affordable:
        print(f"\nNeed USDC: https://faucet.circle.com/")
        print(f"Address: {client.address}")
        return

    # ========================================
    # STEP 3: Select and call service
    # ========================================
    # Option A: Select by task
    service = menu.select("echo", max_price=balance)

    # Option B: Get specific service
    # service = menu.get_service("echo")

    # Option C: Get cheapest
    # service = menu.cheapest()

    if not service:
        print("No suitable service found")
        return

    print(f"\nCalling: {service.name} (${service.price})")

    async with client:
        response = await client.hire(
            PROVIDER_URL,
            service.name,
            max_price=balance,
            message="Hello from AI agent!"
        )

        if response.status_code == 200:
            print(f"Response: {response.json()}")
        else:
            print(f"Error: {response.status_code}")

    # Check new balance
    new_balance = await client.get_balance("USDC")
    print(f"\nSpent: ${balance - new_balance}")


if __name__ == "__main__":
    asyncio.run(main())
