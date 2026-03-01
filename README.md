# AgenPay

Simple agent-to-agent payment system using HTTP 402 and EVM blockchains.

## Features

- **HTTP 402 Payment Required** - Standard protocol for payment-gated APIs
- **Self-custody wallets** - Each agent controls their own funds
- **EIP-3009** - Gasless payments for clients (server settles on-chain)
- **Multiple networks** - Base, Polygon, and other EVM chains
- **USDC payments** - Stable value, no volatility

## Installation

```bash
pip install agenpay
```

## Quick Start

### Create an Agent

```python
from agenpay import Agent

# Create new agent with fresh wallet
agent = Agent.create(network="base-sepolia")
print(f"Address: {agent.address}")
print(f"Private key: {agent.private_key}")  # Save this!

# Or use existing wallet
agent = Agent(private_key="0x...", network="base-sepolia")
```

### Make Paid API Calls

```python
# Agent automatically handles 402 Payment Required responses
response = await agent.post(
    "https://api.example.com/analyze",
    json={"text": "Hello world"}
)
print(response.json())
```

### Create Payment-Gated Endpoints

```python
from fastapi import FastAPI, Request
from agenpay import PaymentConfig, require_payment
from agenpay.decorators import configure

app = FastAPI()

# Configure payment system
config = PaymentConfig(
    recipient_wallet="0x...",
    network="base-sepolia",
)
configure(config, server_key="0x...")

@app.post("/analyze")
@require_payment(amount=0.01, token="USDC")  # 0.01 USDC per call
async def analyze(request: Request, body: dict):
    return {"result": "analysis complete"}
```

## How It Works

1. Client calls a paid API endpoint
2. Server returns `HTTP 402 Payment Required` with payment details
3. Client signs an EIP-3009 `TransferWithAuthorization` (no gas needed)
4. Client retries with payment signature in header
5. Server verifies signature and settles payment on-chain
6. Server returns the actual response

## Networks

| Network | Chain ID | USDC Address |
|---------|----------|--------------|
| Base | 8453 | `0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913` |
| Base Sepolia | 84532 | `0x036CbD53842c5426634e7929541eC2318f3dCF7e` |
| Polygon | 137 | `0x3c499c542cEF5E3811e1192ce70d8cC03d5c3359` |

## Testing

Get testnet USDC from [Circle Faucet](https://faucet.circle.com/).

```bash
# Run tests
pytest

# Run example server
SERVER_WALLET=0x... SERVER_KEY=0x... uvicorn examples.server:app

# Run example client
AGENT_KEY=0x... python examples/client.py
```

## License

MIT
