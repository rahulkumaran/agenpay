"""
Example: Two agents transacting - one provides a service, the other pays for it.

This demonstrates the full agent-to-agent payment flow.
"""

import os
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from pydantic import BaseModel
import uvicorn
import threading
import time

from agenpay import Agent, PaymentConfig, require_payment
from agenpay.decorators import configure


# Agent B: The service provider
# =============================

provider_app = FastAPI(title="Agent B - Service Provider")


class TaskRequest(BaseModel):
    task: str


class TaskResponse(BaseModel):
    result: str
    cost_usdc: float
    payment_tx: str


# This would be loaded from env in production
PROVIDER_KEY = os.environ.get("PROVIDER_KEY")
PROVIDER_WALLET = None


@asynccontextmanager
async def provider_lifespan(app: FastAPI):
    global PROVIDER_WALLET
    if PROVIDER_KEY:
        from agenpay import Wallet
        wallet = Wallet(PROVIDER_KEY, network="base-sepolia")
        PROVIDER_WALLET = wallet.address

        config = PaymentConfig(
            recipient_wallet=PROVIDER_WALLET,
            network="base-sepolia",
        )
        configure(config, PROVIDER_KEY)
        print(f"Provider Agent B started")
        print(f"Wallet: {PROVIDER_WALLET}")
    yield


provider_app = FastAPI(title="Agent B - Service Provider", lifespan=provider_lifespan)


@provider_app.post("/task", response_model=TaskResponse)
@require_payment(amount=0.05, token="USDC")  # 0.05 USDC per task
async def execute_task(request: Request, body: TaskRequest):
    """Execute a task for the calling agent."""
    # Simulate task execution
    result = f"Completed: {body.task.upper()}"

    return TaskResponse(
        result=result,
        cost_usdc=0.05,
        payment_tx=request.state.payment_tx,
    )


# Agent A: The client agent
# =========================

async def run_client_agent():
    """Run Agent A, which pays Agent B for services."""
    client_key = os.environ.get("CLIENT_KEY")

    if not client_key:
        print("CLIENT_KEY not set. Creating new agent...")
        agent = Agent.create(network="base-sepolia")
        print(f"Agent A created: {agent.address}")
        print(f"Private key: {agent.private_key}")
        print("Fund this wallet and set CLIENT_KEY env var to continue.")
        return

    agent = Agent(private_key=client_key, network="base-sepolia")
    print(f"Agent A started: {agent.address}")

    balance = await agent.get_balance()
    print(f"Balance: {balance} USDC")

    if balance < 0.05:
        print("Insufficient balance. Need at least 0.05 USDC.")
        return

    # Call Agent B's service
    print("\nAgent A calling Agent B for task execution...")

    async with agent:
        response = await agent.post(
            "http://localhost:8001/task",
            json={"task": "analyze market data"},
        )

        if response.status_code == 200:
            result = response.json()
            print("\nTask completed!")
            print(f"Result: {result['result']}")
            print(f"Cost: {result['cost_usdc']} USDC")
            print(f"Payment TX: {result['payment_tx']}")
        else:
            print(f"Failed: {response.status_code}")
            print(response.text)


def run_server():
    """Run the provider server in a thread."""
    uvicorn.run(provider_app, host="0.0.0.0", port=8001, log_level="warning")


async def main():
    print("=" * 50)
    print("Agent-to-Agent Payment Demo")
    print("=" * 50)

    if not PROVIDER_KEY:
        print("\nPROVIDER_KEY not set. Please set environment variables:")
        print("  PROVIDER_KEY=0x... (Agent B's private key)")
        print("  CLIENT_KEY=0x... (Agent A's private key)")
        print("\nBoth agents need funded wallets on Base Sepolia.")
        return

    # Start provider server in background
    print("\nStarting Agent B (provider)...")
    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()
    time.sleep(2)  # Wait for server to start

    # Run client agent
    await run_client_agent()


if __name__ == "__main__":
    asyncio.run(main())
