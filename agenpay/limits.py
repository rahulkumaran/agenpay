"""Spending limits for agents."""

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional, List
from pydantic import BaseModel


class SpendingLimits(BaseModel):
    """Configure spending limits for an agent."""
    per_transaction: Optional[float] = None  # Max USDC per single payment
    daily: Optional[float] = None            # Max USDC per day
    weekly: Optional[float] = None           # Max USDC per week
    monthly: Optional[float] = None          # Max USDC per month

    def validate_transaction(self, amount: float, tracker: "SpendingTracker") -> None:
        """
        Validate a transaction against limits.

        Raises:
            SpendingLimitExceeded: If any limit would be exceeded
        """
        # Check per-transaction limit
        if self.per_transaction is not None and amount > self.per_transaction:
            raise SpendingLimitExceeded(
                f"Transaction of {amount} USDC exceeds per-transaction limit of {self.per_transaction} USDC"
            )

        # Check daily limit
        if self.daily is not None:
            daily_spent = tracker.get_spent(period="daily")
            if daily_spent + amount > self.daily:
                remaining = max(0, self.daily - daily_spent)
                raise SpendingLimitExceeded(
                    f"Transaction would exceed daily limit. "
                    f"Spent today: {daily_spent:.2f} USDC, Limit: {self.daily} USDC, "
                    f"Remaining: {remaining:.2f} USDC"
                )

        # Check weekly limit
        if self.weekly is not None:
            weekly_spent = tracker.get_spent(period="weekly")
            if weekly_spent + amount > self.weekly:
                remaining = max(0, self.weekly - weekly_spent)
                raise SpendingLimitExceeded(
                    f"Transaction would exceed weekly limit. "
                    f"Spent this week: {weekly_spent:.2f} USDC, Limit: {self.weekly} USDC, "
                    f"Remaining: {remaining:.2f} USDC"
                )

        # Check monthly limit
        if self.monthly is not None:
            monthly_spent = tracker.get_spent(period="monthly")
            if monthly_spent + amount > self.monthly:
                remaining = max(0, self.monthly - monthly_spent)
                raise SpendingLimitExceeded(
                    f"Transaction would exceed monthly limit. "
                    f"Spent this month: {monthly_spent:.2f} USDC, Limit: {self.monthly} USDC, "
                    f"Remaining: {remaining:.2f} USDC"
                )


class SpendingLimitExceeded(Exception):
    """Raised when a spending limit would be exceeded."""
    pass


@dataclass
class Transaction:
    """Record of a payment transaction."""
    amount: float        # Amount in USDC
    timestamp: float     # Unix timestamp
    recipient: str       # Recipient address
    tx_hash: str         # Blockchain transaction hash
    resource: str = ""   # API resource accessed


@dataclass
class SpendingTracker:
    """Tracks spending history for limit enforcement."""
    transactions: List[Transaction] = field(default_factory=list)
    persist_path: Optional[Path] = None

    def __post_init__(self):
        if self.persist_path:
            self._load()

    def record(self, amount: float, recipient: str, tx_hash: str, resource: str = "") -> None:
        """Record a completed transaction."""
        tx = Transaction(
            amount=amount,
            timestamp=time.time(),
            recipient=recipient,
            tx_hash=tx_hash,
            resource=resource,
        )
        self.transactions.append(tx)
        if self.persist_path:
            self._save()

    def get_spent(self, period: str) -> float:
        """
        Get total spent in a time period.

        Args:
            period: "daily", "weekly", or "monthly"

        Returns:
            Total USDC spent in the period
        """
        now = time.time()

        if period == "daily":
            cutoff = now - 86400  # 24 hours
        elif period == "weekly":
            cutoff = now - 604800  # 7 days
        elif period == "monthly":
            cutoff = now - 2592000  # 30 days
        else:
            raise ValueError(f"Unknown period: {period}")

        return sum(
            tx.amount for tx in self.transactions
            if tx.timestamp >= cutoff
        )

    def get_remaining(self, limits: SpendingLimits) -> dict:
        """Get remaining budget for each limit period."""
        result = {}

        if limits.per_transaction is not None:
            result["per_transaction"] = limits.per_transaction

        if limits.daily is not None:
            spent = self.get_spent("daily")
            result["daily"] = max(0, limits.daily - spent)
            result["daily_spent"] = spent

        if limits.weekly is not None:
            spent = self.get_spent("weekly")
            result["weekly"] = max(0, limits.weekly - spent)
            result["weekly_spent"] = spent

        if limits.monthly is not None:
            spent = self.get_spent("monthly")
            result["monthly"] = max(0, limits.monthly - spent)
            result["monthly_spent"] = spent

        return result

    def clear_history(self, before: Optional[float] = None) -> int:
        """
        Clear transaction history.

        Args:
            before: Only clear transactions before this timestamp.
                   If None, clears all.

        Returns:
            Number of transactions cleared
        """
        if before is None:
            count = len(self.transactions)
            self.transactions = []
        else:
            original = len(self.transactions)
            self.transactions = [tx for tx in self.transactions if tx.timestamp >= before]
            count = original - len(self.transactions)

        if self.persist_path:
            self._save()
        return count

    def _save(self) -> None:
        """Save transactions to disk."""
        if not self.persist_path:
            return

        data = [
            {
                "amount": tx.amount,
                "timestamp": tx.timestamp,
                "recipient": tx.recipient,
                "tx_hash": tx.tx_hash,
                "resource": tx.resource,
            }
            for tx in self.transactions
        ]

        self.persist_path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.persist_path, "w") as f:
            json.dump(data, f, indent=2)

    def _load(self) -> None:
        """Load transactions from disk."""
        if not self.persist_path or not self.persist_path.exists():
            return

        try:
            with open(self.persist_path) as f:
                data = json.load(f)

            self.transactions = [
                Transaction(**tx) for tx in data
            ]
        except (json.JSONDecodeError, KeyError):
            self.transactions = []
