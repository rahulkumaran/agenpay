"""
Test AgenPay locally without real USDC.

This script tests the basic flow:
1. Create agents
2. Start a payable server
3. Call the server (payment will fail but flow is tested)

For full testing with real payments, use Base Sepolia testnet.
"""

import asyncio
import threading
import time

from agenpay import Agent


async def main():
    print("=" * 60)
    print("AgenPay Local Test (no real USDC needed)")
    print("=" * 60)

    # 1. Create agents
    print("\n1. Creating agents...")
    provider = Agent.create(network="base-sepolia")
    client = Agent.create(network="base-sepolia")

    print(f"   Provider: {provider.address}")
    print(f"   Client: {client.address}")

    # 2. Register services on provider
    print("\n2. Registering services...")

    @provider.payable(amount=0.01, description="Echo service")
    async def echo(message: str) -> dict:
        return {"echo": message}

    @provider.payable(amount=0.02, description="Uppercase service")
    async def uppercase(text: str) -> dict:
        return {"result": text.upper()}

    print(f"   Registered {len(provider.services)} services:")
    for name, svc in provider.services.items():
        print(f"   - /{name}: ${svc.price} USDC")

    # 3. Start provider server in background
    print("\n3. Starting provider server on http://localhost:8001...")

    def run_server():
        asyncio.run(provider.serve(port=8001, log_level="warning"))

    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()
    time.sleep(2)

    # 4. Test service discovery (free endpoint)
    print("\n4. Testing service discovery...")
    async with client:
        response = await client.get("http://localhost:8001/")
        if response.status_code == 200:
            data = response.json()
            print(f"   ✅ Agent: {data['agent']}")
            print(f"   ✅ Network: {data['network']}")
            print(f"   ✅ Services: {len(data['services'])}")
            for svc in data["services"]:
                print(f"      - {svc['name']}: {svc['price']}")
        else:
            print(f"   ❌ Failed: {response.status_code}")

        # 5. Test health endpoint (free)
        print("\n5. Testing health endpoint...")
        response = await client.get("http://localhost:8001/health")
        if response.status_code == 200:
            print(f"   ✅ Health: {response.json()}")
        else:
            print(f"   ❌ Failed: {response.status_code}")

        # 6. Test paid endpoint (will return 402)
        print("\n6. Testing paid endpoint (expecting 402)...")
        response = await client.post(
            "http://localhost:8001/echo",
            json={"message": "Hello!"},
        )
        print(f"   Status: {response.status_code}")
        if response.status_code == 402:
            print("   ✅ Got 402 Payment Required (expected!)")
            data = response.json()
            print(f"   Payment info: {data['payment']}")
        elif response.status_code == 200:
            print(f"   ✅ Got response: {response.json()}")
        else:
            print(f"   Response: {response.text}")

    print("\n" + "=" * 60)
    print("Local test complete!")
    print("=" * 60)
    print("\nTo test with real payments:")
    print("1. Get testnet USDC from https://faucet.circle.com/")
    print("2. Fund the client wallet")
    print("3. Run examples/payable_agent.py")


if __name__ == "__main__":
    asyncio.run(main())
