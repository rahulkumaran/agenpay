# Testing AgenPay - Full Payment Flow

This guide walks you through testing the complete payment flow on Base Sepolia testnet.

## Prerequisites

- Python 3.10+
- ~5 minutes

---

## Step 1: Install AgenPay

```bash
cd /Users/rahulkumaran/Desktop/agenpay
pip install -e .
```

---

## Step 2: Create Two Wallets

You need two wallets:
- **Provider** - Receives payments (runs the server)
- **Client** - Makes payments (calls the server)

```bash
python3 -c "
from agenpay import Agent

print('Creating wallets...\n')

provider = Agent.create(network='base-sepolia')
client = Agent.create(network='base-sepolia')

print('=== PROVIDER (receives payments) ===')
print(f'Address: {provider.address}')
print(f'Private Key: {provider.private_key}')

print('\n=== CLIENT (makes payments) ===')
print(f'Address: {client.address}')
print(f'Private Key: {client.private_key}')

print('\n⚠️  SAVE THESE KEYS! You need them for the next steps.')
"
```

**Save the output!** You'll need both private keys.

---

## Step 3: Fund the Client Wallet with Testnet USDC

The client needs USDC to pay for services.

### Option A: Circle Faucet (Recommended)

1. Go to: https://faucet.circle.com/
2. Connect your wallet or just paste the **CLIENT address**
3. Select **Base Sepolia**
4. Request USDC
5. Wait ~30 seconds for tokens to arrive

### Option B: Bridge from Sepolia

If Circle faucet doesn't work:
1. Get Sepolia ETH from https://sepoliafaucet.com/
2. Bridge to Base Sepolia via https://bridge.base.org/

---

## Step 4: Fund Provider with ETH for Gas

The provider needs a tiny amount of ETH to submit payment transactions.

1. Go to: https://www.alchemy.com/faucets/base-sepolia
2. Paste the **PROVIDER address**
3. Request Base Sepolia ETH

---

## Step 5: Verify Balances

```bash
# Check client USDC balance
python3 -c "
import asyncio
from agenpay import Agent

async def main():
    # Replace with YOUR client private key
    client = Agent(private_key='YOUR_CLIENT_PRIVATE_KEY', network='base-sepolia')
    balance = await client.get_balance('USDC')
    print(f'Client address: {client.address}')
    print(f'Client USDC balance: {balance}')

asyncio.run(main())
"
```

You should see a balance > 0. If not, wait a minute and try again.

---

## Step 6: Start the Provider Server

Open **Terminal 1**:

```bash
cd /Users/rahulkumaran/Desktop/agenpay

# Replace with YOUR provider private key
export PROVIDER_KEY="YOUR_PROVIDER_PRIVATE_KEY"

python3 << 'EOF'
import asyncio
import os
from agenpay import Agent

async def main():
    provider = Agent(
        private_key=os.environ["PROVIDER_KEY"],
        network="base-sepolia"
    )

    print(f"Provider address: {provider.address}")
    print(f"Network: base-sepolia")

    # Register a paid service
    @provider.payable(amount=0.01, description="Echo service - returns your message")
    async def echo(message: str) -> dict:
        print(f"  [echo] Received: {message}")
        return {"echo": message, "from": provider.address}

    @provider.payable(amount=0.02, description="Uppercase service")
    async def uppercase(text: str) -> dict:
        print(f"  [uppercase] Received: {text}")
        return {"result": text.upper()}

    print(f"\nServices registered:")
    for name, svc in provider.services.items():
        print(f"  POST /{name} - {svc.price} USDC - {svc.description}")

    print(f"\nStarting server on http://localhost:8001")
    print("Waiting for payments...\n")

    await provider.serve(host="0.0.0.0", port=8001)

asyncio.run(main())
EOF
```

Leave this running. You should see:
```
Provider address: 0x...
Services registered:
  POST /echo - 0.01 USDC - Echo service
  POST /uppercase - 0.02 USDC - Uppercase service

Starting server on http://localhost:8001
Waiting for payments...
```

---

## Step 7: Test Service Discovery (Free)

Open **Terminal 2**:

```bash
# Test the free discovery endpoint
curl http://localhost:8001/
```

You should see:
```json
{
  "agent": "0x...",
  "network": "base-sepolia",
  "services": [
    {"name": "echo", "endpoint": "/echo", "price": "0.01 USDC", ...},
    {"name": "uppercase", "endpoint": "/uppercase", "price": "0.02 USDC", ...}
  ]
}
```

---

## Step 8: Make a Payment!

In **Terminal 2**, run the client:

```bash
cd /Users/rahulkumaran/Desktop/agenpay

# Replace with YOUR client private key
export CLIENT_KEY="YOUR_CLIENT_PRIVATE_KEY"

python3 << 'EOF'
import asyncio
import os
from agenpay import Agent

async def main():
    client = Agent(
        private_key=os.environ["CLIENT_KEY"],
        network="base-sepolia"
    )

    print(f"Client address: {client.address}")

    # Check balance before
    balance_before = await client.get_balance("USDC")
    print(f"Balance before: {balance_before} USDC")

    print("\n--- Calling /echo (costs 0.01 USDC) ---")

    async with client:
        response = await client.post(
            "http://localhost:8001/echo",
            json={"message": "Hello from the client!"}
        )

        print(f"Status: {response.status_code}")

        if response.status_code == 200:
            print(f"Response: {response.json()}")

            # Check for payment confirmation
            tx_hash = response.headers.get("x-payment-response")
            if tx_hash:
                print(f"\n✅ Payment TX: {tx_hash}")
                print(f"   View on BaseScan: https://sepolia.basescan.org/tx/{tx_hash}")
        else:
            print(f"Error: {response.text}")

    # Check balance after
    balance_after = await client.get_balance("USDC")
    print(f"\nBalance after: {balance_after} USDC")
    print(f"Spent: {balance_before - balance_after} USDC")

asyncio.run(main())
EOF
```

---

## Step 9: Verify the Payment

You should see output like:

```
Client address: 0x...
Balance before: 10.0 USDC

--- Calling /echo (costs 0.01 USDC) ---
Status: 200
Response: {'echo': 'Hello from the client!', 'from': '0x...'}

✅ Payment TX: 0x1234...
   View on BaseScan: https://sepolia.basescan.org/tx/0x1234...

Balance after: 9.99 USDC
Spent: 0.01 USDC
```

Click the BaseScan link to see the on-chain transaction!

---

## Step 10: Check Provider Received Payment

```bash
python3 -c "
import asyncio
from agenpay import Agent

async def main():
    # Replace with YOUR provider private key
    provider = Agent(private_key='YOUR_PROVIDER_PRIVATE_KEY', network='base-sepolia')
    balance = await provider.get_balance('USDC')
    print(f'Provider address: {provider.address}')
    print(f'Provider USDC balance: {balance}')

asyncio.run(main())
"
```

The provider should now have 0.01 USDC!

---

## Full Test Script

Here's a complete script that does everything:

```bash
cd /Users/rahulkumaran/Desktop/agenpay

export PROVIDER_KEY="0x..."  # Your provider key
export CLIENT_KEY="0x..."    # Your client key

python3 examples/payable_agent.py
```

---

## Troubleshooting

### "Insufficient balance"
- Make sure you funded the CLIENT wallet with USDC
- Wait a minute for the faucet transaction to confirm

### "Transaction failed"
- Make sure the PROVIDER wallet has ETH for gas
- Get testnet ETH from https://www.alchemy.com/faucets/base-sepolia

### "Connection refused"
- Make sure the provider server is running on port 8001
- Check Terminal 1 for errors

### Payment stuck
- The provider needs ETH to submit the settlement transaction
- Fund provider with testnet ETH

---

## What Just Happened?

1. **Client called /echo** without payment
2. **Provider returned 402** Payment Required with payment details
3. **Client signed EIP-3009** USDC transfer authorization
4. **Client retried** with signed payment in header
5. **Provider verified** the signature
6. **Provider submitted** the USDC transfer on-chain
7. **Provider returned** the response with tx hash
8. **USDC moved** from client to provider on Base Sepolia!

This is the x402 protocol - HTTP 402 Payment Required with EIP-3009 gasless USDC transfers.
