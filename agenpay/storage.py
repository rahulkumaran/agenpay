"""Storage backends for transaction logging."""

import time
from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from dataclasses import dataclass

from agenpay.limits import Transaction, SpendingTracker


class StorageBackend(ABC):
    """Abstract base class for storage backends."""

    @abstractmethod
    async def record_transaction(self, agent_id: str, tx: Transaction) -> str:
        """Record a transaction. Returns record ID."""
        pass

    @abstractmethod
    async def get_transactions(
        self,
        agent_id: str,
        since: Optional[float] = None,
        limit: int = 1000,
    ) -> List[Transaction]:
        """Get transactions for an agent."""
        pass

    @abstractmethod
    async def get_spending(
        self,
        agent_id: str,
        period: str,
    ) -> float:
        """Get total spending for a period (daily/weekly/monthly)."""
        pass


class SupabaseStorage(StorageBackend):
    """Supabase storage backend for transaction logging."""

    def __init__(
        self,
        url: str,
        key: str,
        table_name: str = "agent_transactions",
    ):
        """
        Initialize Supabase storage.

        Args:
            url: Supabase project URL
            key: Supabase anon/service key
            table_name: Table name for transactions
        """
        try:
            from supabase import create_client, Client
        except ImportError:
            raise ImportError(
                "supabase package required. Install with: pip install supabase"
            )

        self.client: Client = create_client(url, key)
        self.table_name = table_name

    async def record_transaction(self, agent_id: str, tx: Transaction) -> str:
        """Record a transaction to Supabase."""
        data = {
            "agent_id": agent_id,
            "amount": tx.amount,
            "recipient": tx.recipient,
            "tx_hash": tx.tx_hash,
            "resource": tx.resource,
            "timestamp": tx.timestamp,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(tx.timestamp)),
        }

        result = self.client.table(self.table_name).insert(data).execute()
        return result.data[0]["id"] if result.data else ""

    async def get_transactions(
        self,
        agent_id: str,
        since: Optional[float] = None,
        limit: int = 1000,
    ) -> List[Transaction]:
        """Get transactions from Supabase."""
        query = self.client.table(self.table_name).select("*").eq("agent_id", agent_id)

        if since:
            since_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(since))
            query = query.gte("created_at", since_iso)

        query = query.order("timestamp", desc=True).limit(limit)
        result = query.execute()

        return [
            Transaction(
                amount=row["amount"],
                timestamp=row["timestamp"],
                recipient=row["recipient"],
                tx_hash=row["tx_hash"],
                resource=row.get("resource", ""),
            )
            for row in result.data
        ]

    async def get_spending(self, agent_id: str, period: str) -> float:
        """Get total spending for a period."""
        now = time.time()

        if period == "daily":
            since = now - 86400
        elif period == "weekly":
            since = now - 604800
        elif period == "monthly":
            since = now - 2592000
        else:
            raise ValueError(f"Unknown period: {period}")

        since_iso = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(since))

        # Use Supabase RPC for sum, or fetch and sum client-side
        result = (
            self.client.table(self.table_name)
            .select("amount")
            .eq("agent_id", agent_id)
            .gte("created_at", since_iso)
            .execute()
        )

        return sum(row["amount"] for row in result.data)

    async def get_agent_summary(self, agent_id: str) -> Dict[str, Any]:
        """Get spending summary for an agent."""
        return {
            "daily_spent": await self.get_spending(agent_id, "daily"),
            "weekly_spent": await self.get_spending(agent_id, "weekly"),
            "monthly_spent": await self.get_spending(agent_id, "monthly"),
            "total_transactions": await self._count_transactions(agent_id),
        }

    async def _count_transactions(self, agent_id: str) -> int:
        """Count total transactions for an agent."""
        result = (
            self.client.table(self.table_name)
            .select("id", count="exact")
            .eq("agent_id", agent_id)
            .execute()
        )
        return result.count or 0

    async def get_all_agents(self) -> List[Dict[str, Any]]:
        """Get summary for all agents."""
        # Get distinct agent IDs
        result = self.client.table(self.table_name).select("agent_id").execute()
        agent_ids = list(set(row["agent_id"] for row in result.data))

        summaries = []
        for agent_id in agent_ids:
            summary = await self.get_agent_summary(agent_id)
            summary["agent_id"] = agent_id
            summaries.append(summary)

        return summaries


class SupabaseTracker(SpendingTracker):
    """SpendingTracker that syncs with Supabase."""

    def __init__(
        self,
        agent_id: str,
        storage: SupabaseStorage,
    ):
        """
        Initialize Supabase-backed tracker.

        Args:
            agent_id: Unique identifier for this agent
            storage: SupabaseStorage instance
        """
        super().__init__()
        self.agent_id = agent_id
        self.storage = storage
        self._initialized = False

    async def init(self) -> "SupabaseTracker":
        """Load existing transactions from Supabase."""
        # Load last 30 days of transactions
        since = time.time() - 2592000
        self.transactions = await self.storage.get_transactions(
            self.agent_id, since=since
        )
        self._initialized = True
        return self

    def record(
        self,
        amount: float,
        recipient: str,
        tx_hash: str,
        resource: str = "",
    ) -> None:
        """Record transaction locally and queue for Supabase sync."""
        super().record(amount, recipient, tx_hash, resource)
        # Note: Async upload happens separately

    async def record_async(
        self,
        amount: float,
        recipient: str,
        tx_hash: str,
        resource: str = "",
    ) -> str:
        """Record transaction and sync to Supabase."""
        tx = Transaction(
            amount=amount,
            timestamp=time.time(),
            recipient=recipient,
            tx_hash=tx_hash,
            resource=resource,
        )
        self.transactions.append(tx)
        return await self.storage.record_transaction(self.agent_id, tx)

    async def sync(self) -> int:
        """Sync any pending transactions to Supabase."""
        # For now, transactions are synced immediately via record_async
        # This method exists for future batch sync support
        return 0


# SQL schema for reference
SUPABASE_SCHEMA = """
-- Create the transactions table
CREATE TABLE agent_transactions (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    agent_id TEXT NOT NULL,
    amount DECIMAL(20, 6) NOT NULL,
    recipient TEXT NOT NULL,
    tx_hash TEXT NOT NULL,
    resource TEXT,
    timestamp DOUBLE PRECISION NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),

    -- Indexes for common queries
    CONSTRAINT positive_amount CHECK (amount >= 0)
);

-- Index for agent lookups
CREATE INDEX idx_agent_transactions_agent_id ON agent_transactions(agent_id);

-- Index for time-based queries
CREATE INDEX idx_agent_transactions_created_at ON agent_transactions(created_at);

-- Composite index for agent + time queries
CREATE INDEX idx_agent_transactions_agent_time ON agent_transactions(agent_id, created_at DESC);

-- Enable Row Level Security (optional but recommended)
ALTER TABLE agent_transactions ENABLE ROW LEVEL SECURITY;

-- Policy to allow agents to only see their own transactions
-- (requires auth.uid() to match agent_id pattern)
-- CREATE POLICY "Agents can view own transactions" ON agent_transactions
--     FOR SELECT USING (agent_id = auth.uid()::text);

-- View for spending summaries
CREATE OR REPLACE VIEW agent_spending_summary AS
SELECT
    agent_id,
    COUNT(*) as total_transactions,
    SUM(amount) as total_spent,
    SUM(CASE WHEN created_at > NOW() - INTERVAL '1 day' THEN amount ELSE 0 END) as daily_spent,
    SUM(CASE WHEN created_at > NOW() - INTERVAL '7 days' THEN amount ELSE 0 END) as weekly_spent,
    SUM(CASE WHEN created_at > NOW() - INTERVAL '30 days' THEN amount ELSE 0 END) as monthly_spent,
    MAX(created_at) as last_transaction
FROM agent_transactions
GROUP BY agent_id;
"""
