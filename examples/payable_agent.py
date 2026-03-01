"""
Example: Self-monetizing agent using @agent.payable() decorator.

This demonstrates the simplified API for creating payable agents.
No FastAPI or server setup required - just decorate functions!
"""

import os
import asyncio
import threading
import time

from agenpay import Agent


# ============================================
# Agent B: The service provider (Payable Agent)
# ============================================

async def run_payable_agent():
    """Run a payable agent that offers paid services."""
    provider_key = os.environ.get("PROVIDER_KEY")

    if not provider_key:
        print("PROVIDER_KEY not set. Creating new agent...")
        agent = Agent.create(network="base-sepolia")
        print(f"Agent created: {agent.address}")
        print(f"Private key: {agent.private_key}")
        print("Set PROVIDER_KEY env var to continue.")
        return

    agent = Agent(private_key=provider_key, network="base-sepolia")
    print(f"Payable Agent started: {agent.address}")

    # Register paid services with simple decorators
    @agent.payable(amount=0.05, description="Analyze text sentiment")
    async def analyze(text: str) -> dict:
        """Analyze the sentiment of the given text."""
        # Simulate analysis
        if "good" in text.lower() or "great" in text.lower():
            sentiment = "positive"
            confidence = 0.92
        elif "bad" in text.lower() or "terrible" in text.lower():
            sentiment = "negative"
            confidence = 0.88
        else:
            sentiment = "neutral"
            confidence = 0.75

        return {
            "sentiment": sentiment,
            "confidence": confidence,
            "text_length": len(text),
        }

    @agent.payable(amount=0.10, description="Summarize text content")
    async def summarize(text: str, max_length: int = 100) -> dict:
        """Summarize the given text."""
        # Simulate summarization
        words = text.split()
        if len(words) > max_length // 5:
            summary = " ".join(words[: max_length // 5]) + "..."
        else:
            summary = text

        return {
            "summary": summary,
            "original_length": len(text),
            "summary_length": len(summary),
        }

    @agent.payable(amount=0.02, description="Simple echo service")
    def echo(message: str) -> dict:
        """Echo back the message (sync function example)."""
        return {"echo": message, "length": len(message)}

    print(f"\nRegistered {len(agent.services)} services:")
    for name, service in agent.services.items():
        print(f"  - /{name}: {service.price} {service.token} - {service.description}")

    print("\nStarting server on http://localhost:8001")
    print("Endpoints:")
    print("  GET  /        - Service discovery")
    print("  GET  /health  - Health check")
    print("  POST /analyze - Sentiment analysis (0.05 USDC)")
    print("  POST /summarize - Text summarization (0.10 USDC)")
    print("  POST /echo    - Echo service (0.02 USDC)")

    await agent.serve(host="0.0.0.0", port=8001)


# ============================================
# Agent A: The client (pays for services)
# ============================================

async def run_client_agent():
    """Run a client agent that pays for services."""
    client_key = os.environ.get("CLIENT_KEY")

    if not client_key:
        print("CLIENT_KEY not set. Creating new agent...")
        agent = Agent.create(network="base-sepolia")
        print(f"Agent created: {agent.address}")
        print(f"Private key: {agent.private_key}")
        print("Fund this wallet and set CLIENT_KEY env var to continue.")
        return

    agent = Agent(private_key=client_key, network="base-sepolia")
    print(f"Client Agent started: {agent.address}")

    balance = await agent.get_balance()
    print(f"Balance: {balance} USDC")

    if balance < 0.17:  # Need enough for all 3 calls
        print("Insufficient balance. Need at least 0.17 USDC for demo.")
        return

    async with agent:
        # First, discover available services
        print("\n--- Discovering services ---")
        response = await agent.get("http://localhost:8001/")
        services = response.json()
        print(f"Agent: {services['agent']}")
        print(f"Network: {services['network']}")
        print("Available services:")
        for svc in services["services"]:
            print(f"  - {svc['endpoint']}: {svc['price']} - {svc['description']}")

        # Call the analyze service
        print("\n--- Calling /analyze (0.05 USDC) ---")
        response = await agent.post(
            "http://localhost:8001/analyze",
            json={"text": "This product is great! I love it."},
        )
        if response.status_code == 200:
            result = response.json()
            print(f"Result: {result}")
        else:
            print(f"Error: {response.status_code} - {response.text}")

        # Call the summarize service
        print("\n--- Calling /summarize (0.10 USDC) ---")
        response = await agent.post(
            "http://localhost:8001/summarize",
            json={
                "text": "This is a long piece of text that needs to be summarized. "
                "It contains multiple sentences and ideas that should be condensed.",
                "max_length": 50,
            },
        )
        if response.status_code == 200:
            result = response.json()
            print(f"Result: {result}")
        else:
            print(f"Error: {response.status_code} - {response.text}")

        # Call the echo service
        print("\n--- Calling /echo (0.02 USDC) ---")
        response = await agent.post(
            "http://localhost:8001/echo",
            json={"message": "Hello from Agent A!"},
        )
        if response.status_code == 200:
            result = response.json()
            print(f"Result: {result}")
        else:
            print(f"Error: {response.status_code} - {response.text}")

    print("\n--- Demo complete! ---")
    new_balance = await agent.get_balance()
    print(f"Starting balance: {balance} USDC")
    print(f"Ending balance: {new_balance} USDC")
    print(f"Total spent: {balance - new_balance} USDC")


def run_server():
    """Run the payable agent server in a thread."""
    asyncio.run(run_payable_agent())


async def main():
    print("=" * 50)
    print("Payable Agent Demo")
    print("=" * 50)

    provider_key = os.environ.get("PROVIDER_KEY")
    client_key = os.environ.get("CLIENT_KEY")

    if not provider_key or not client_key:
        print("\nPlease set environment variables:")
        print("  PROVIDER_KEY=0x... (Payable agent's private key)")
        print("  CLIENT_KEY=0x... (Client agent's private key)")
        print("\nBoth agents need funded wallets on Base Sepolia.")

        # Generate sample keys for testing
        print("\n--- Generating sample agents ---")
        provider = Agent.create(network="base-sepolia")
        client = Agent.create(network="base-sepolia")
        print(f"Provider: {provider.address}")
        print(f"  Private key: {provider.private_key}")
        print(f"Client: {client.address}")
        print(f"  Private key: {client.private_key}")
        return

    # Start payable agent server in background
    print("\nStarting Payable Agent (server)...")
    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()
    time.sleep(3)  # Wait for server to start

    # Run client agent
    await run_client_agent()


if __name__ == "__main__":
    asyncio.run(main())
