"""
Example: Agent client making paid API calls.

Run with:
    AGENT_KEY=0x... python examples/client.py

The agent needs USDC in its wallet to make payments.
"""

import os
import asyncio
from agenpay import Agent


async def main():
    # Load agent key from environment
    agent_key = os.environ.get("AGENT_KEY")

    if agent_key:
        # Use existing wallet
        agent = Agent(private_key=agent_key, network="base-sepolia")
        print(f"Using existing agent: {agent.address}")
    else:
        # Create new wallet (will need funding)
        agent = Agent.create(network="base-sepolia")
        print(f"Created new agent: {agent.address}")
        print(f"Private key (save this!): {agent.private_key}")
        print("\nFund this wallet with test USDC before making calls.")
        print("Get testnet USDC from: https://faucet.circle.com/")
        return

    # Check balance
    balance = await agent.get_balance()
    print(f"Balance: {balance} USDC")

    if balance < 0.01:
        print("Insufficient balance. Fund the wallet with at least 0.01 USDC.")
        return

    # Make a paid API call
    server_url = os.environ.get("SERVER_URL", "http://localhost:8000")

    print(f"\nCalling {server_url}/analyze...")
    async with agent:
        response = await agent.post(
            f"{server_url}/analyze",
            json={"text": "This is a good example of agent payments!"},
        )

        if response.status_code == 200:
            print("Success!")
            print(f"Response: {response.json()}")
        else:
            print(f"Failed with status {response.status_code}")
            print(f"Response: {response.text}")


if __name__ == "__main__":
    asyncio.run(main())
