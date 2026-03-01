"""
Example: Payment-gated API server.

Run with:
    SERVER_WALLET=0x... SERVER_KEY=0x... uvicorn examples.server:app --reload

The server wallet receives payments, the server key is used to settle them on-chain.
"""

import os
from fastapi import FastAPI, Request
from pydantic import BaseModel

from agenpay import PaymentConfig, require_payment
from agenpay.decorators import configure

app = FastAPI(title="AgenPay Example Server")


# Configure payment system on startup
@app.on_event("startup")
async def startup():
    # In production, load from environment or secrets manager
    server_wallet = os.environ.get("SERVER_WALLET")
    server_key = os.environ.get("SERVER_KEY")
    network = os.environ.get("NETWORK", "base-sepolia")

    if not server_wallet or not server_key:
        print("WARNING: SERVER_WALLET and SERVER_KEY not set. Payment verification disabled.")
        return

    config = PaymentConfig(
        recipient_wallet=server_wallet,
        network=network,
    )
    configure(config, server_key)
    print(f"Payment system configured for {network}")
    print(f"Receiving payments at: {server_wallet}")


class AnalyzeRequest(BaseModel):
    text: str


class AnalyzeResponse(BaseModel):
    word_count: int
    character_count: int
    sentiment: str


# Free endpoint
@app.get("/")
async def root():
    return {"message": "Welcome to AgenPay Example Server", "endpoints": {
        "/analyze": "POST - Analyze text (0.01 USDC)",
        "/premium": "POST - Premium analysis (0.10 USDC)",
    }}


# Paid endpoint - 0.01 USDC per call
@app.post("/analyze", response_model=AnalyzeResponse)
@require_payment(amount=0.01, token="USDC")
async def analyze(request: Request, body: AnalyzeRequest):
    """Basic text analysis - costs 0.01 USDC."""
    text = body.text
    return AnalyzeResponse(
        word_count=len(text.split()),
        character_count=len(text),
        sentiment="positive" if "good" in text.lower() else "neutral",
    )


# More expensive endpoint - 0.10 USDC
@app.post("/premium")
@require_payment(amount=0.10, token="USDC")
async def premium_analyze(request: Request, body: AnalyzeRequest):
    """Premium analysis with more features - costs 0.10 USDC."""
    text = body.text
    words = text.split()

    return {
        "word_count": len(words),
        "character_count": len(text),
        "sentence_count": text.count(".") + text.count("!") + text.count("?"),
        "avg_word_length": sum(len(w) for w in words) / len(words) if words else 0,
        "sentiment": "positive" if "good" in text.lower() else "neutral",
        "payment_tx": request.state.payment_tx,
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
