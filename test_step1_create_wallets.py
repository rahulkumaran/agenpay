"""Step 1: Create wallets for testing.

This creates two agent wallets:
- PROVIDER: Offers paid services, receives payments
- CLIENT: Discovers services, makes payments

Run this once to generate keys, then save them.
"""

from agenpay import Agent

print("=" * 50)
print("CREATING AGENT WALLETS")
print("=" * 50)

provider = Agent.create(network="base-sepolia")
client = Agent.create(network="base-sepolia")

print("\n=== PROVIDER AGENT (offers services) ===")
print(f"Address:     {provider.address}")
print(f"Private Key: {provider.private_key}")

print("\n=== CLIENT AGENT (pays for services) ===")
print(f"Address:     {client.address}")
print(f"Private Key: {client.private_key}")

print("\n" + "=" * 50)
print("SAVE THESE COMMANDS")
print("=" * 50)
print(f'\nexport PROVIDER_KEY="{provider.private_key}"')
print(f'export CLIENT_KEY="{client.private_key}"')

print("\n" + "=" * 50)
print("FUNDING INSTRUCTIONS")
print("=" * 50)

print(f"\n1. Fund CLIENT with testnet USDC (for payments):")
print(f"   https://faucet.circle.com/")
print(f"   Network: Base Sepolia")
print(f"   Address: {client.address}")

print(f"\n2. (Optional) Fund PROVIDER with ETH for gas:")
print(f"   https://www.alchemy.com/faucets/base-sepolia")
print(f"   Address: {provider.address}")

print("\n" + "=" * 50)
print("NEXT STEPS")
print("=" * 50)
print("""
After funding:

  # Terminal 1: Start provider
  export PROVIDER_KEY="<key from above>"
  python test_step2_provider.py

  # Terminal 2: Run client
  export CLIENT_KEY="<key from above>"
  python test_step3_client.py

The client will:
  1. Discover provider's services (FREE)
  2. Show the service menu with prices
  3. Make a payment and call the service
""")
