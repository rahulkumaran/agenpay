"""Step 2: Run the provider server.

This starts an agent that offers paid services.
Other agents can discover these services via the menu endpoint.

Usage:
    export PROVIDER_KEY="0x..."
    python test_step2_provider.py
"""

import asyncio
import os
from agenpay import Agent


async def main():
    provider_key = os.environ.get("PROVIDER_KEY")

    if not provider_key:
        print("ERROR: Set PROVIDER_KEY environment variable")
        print("Usage:")
        print('  export PROVIDER_KEY="0x..."')
        print("  python test_step2_provider.py")
        return

    provider = Agent(private_key=provider_key, network="base-sepolia")

    print("=" * 50)
    print("PROVIDER AGENT")
    print("=" * 50)
    print(f"Address: {provider.address}")
    print(f"Network: base-sepolia")

    # ========================================
    # Register paid services
    # ========================================

    @provider.payable(amount=0.01, description="Echo service - returns your message")
    async def echo(message: str) -> dict:
        """Echo back the message with provider info."""
        print(f"  [PAID] echo called: {message}")
        return {"echo": message, "from": provider.address}

    @provider.payable(amount=0.02, description="Uppercase service - converts text to uppercase")
    async def uppercase(text: str) -> dict:
        """Convert text to uppercase."""
        print(f"  [PAID] uppercase called: {text}")
        return {"result": text.upper(), "original": text}

    @provider.payable(amount=0.05, description="Reverse service - reverses your text")
    async def reverse(text: str) -> dict:
        """Reverse the input text."""
        print(f"  [PAID] reverse called: {text}")
        return {"result": text[::-1], "original": text}

    # ========================================
    # Display menu
    # ========================================
    print("\n" + "=" * 50)
    print("SERVICE MENU (what other agents will see)")
    print("=" * 50)

    total = 0
    for name, svc in provider.services.items():
        print(f"\n  {name}")
        print(f"    Endpoint: POST /{name}")
        print(f"    Price:    ${svc.price} {svc.token}")
        print(f"    Info:     {svc.description}")
        total += svc.price

    print(f"\n  Total (all services): ${total}")

    # ========================================
    # Start server
    # ========================================
    print("\n" + "=" * 50)
    print("SERVER STARTING")
    print("=" * 50)
    print(f"\nListening on: http://localhost:8001")
    print(f"Menu endpoint: http://localhost:8001/ (FREE)")
    print(f"\nOther agents can discover services with:")
    print(f"  menu = await agent.discover('http://localhost:8001')")
    print(f"  print(menu)")
    print("\nWaiting for requests...\n")

    await provider.serve(host="0.0.0.0", port=8001)


if __name__ == "__main__":
    asyncio.run(main())
