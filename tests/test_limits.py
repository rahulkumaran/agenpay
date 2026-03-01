"""Tests for spending limits."""

import time
import pytest
import tempfile
from pathlib import Path

from agenpay.limits import SpendingLimits, SpendingTracker, SpendingLimitExceeded


def test_per_transaction_limit():
    """Test per-transaction limit enforcement."""
    limits = SpendingLimits(per_transaction=1.0)
    tracker = SpendingTracker()

    # Should pass - under limit
    limits.validate_transaction(0.5, tracker)

    # Should pass - exactly at limit
    limits.validate_transaction(1.0, tracker)

    # Should fail - over limit
    with pytest.raises(SpendingLimitExceeded) as exc_info:
        limits.validate_transaction(1.5, tracker)
    assert "per-transaction limit" in str(exc_info.value)


def test_daily_limit():
    """Test daily limit enforcement."""
    limits = SpendingLimits(daily=10.0)
    tracker = SpendingTracker()

    # Record some spending
    tracker.record(amount=3.0, recipient="0x1", tx_hash="tx1")
    tracker.record(amount=4.0, recipient="0x1", tx_hash="tx2")

    # Should pass - 3 + 4 + 2 = 9 < 10
    limits.validate_transaction(2.0, tracker)

    # Should fail - 3 + 4 + 5 = 12 > 10
    with pytest.raises(SpendingLimitExceeded) as exc_info:
        limits.validate_transaction(5.0, tracker)
    assert "daily limit" in str(exc_info.value)
    assert "7.00 USDC" in str(exc_info.value)  # spent today


def test_weekly_limit():
    """Test weekly limit enforcement."""
    limits = SpendingLimits(weekly=50.0)
    tracker = SpendingTracker()

    # Record spending
    tracker.record(amount=20.0, recipient="0x1", tx_hash="tx1")
    tracker.record(amount=20.0, recipient="0x1", tx_hash="tx2")

    # Should pass - 20 + 20 + 5 = 45 < 50
    limits.validate_transaction(5.0, tracker)

    # Should fail - 20 + 20 + 15 = 55 > 50
    with pytest.raises(SpendingLimitExceeded) as exc_info:
        limits.validate_transaction(15.0, tracker)
    assert "weekly limit" in str(exc_info.value)


def test_monthly_limit():
    """Test monthly limit enforcement."""
    limits = SpendingLimits(monthly=100.0)
    tracker = SpendingTracker()

    tracker.record(amount=50.0, recipient="0x1", tx_hash="tx1")
    tracker.record(amount=30.0, recipient="0x1", tx_hash="tx2")

    # Should pass - 50 + 30 + 15 = 95 < 100
    limits.validate_transaction(15.0, tracker)

    # Should fail - 50 + 30 + 25 = 105 > 100
    with pytest.raises(SpendingLimitExceeded) as exc_info:
        limits.validate_transaction(25.0, tracker)
    assert "monthly limit" in str(exc_info.value)


def test_combined_limits():
    """Test multiple limits together."""
    limits = SpendingLimits(
        per_transaction=5.0,
        daily=20.0,
        weekly=100.0,
        monthly=300.0,
    )
    tracker = SpendingTracker()

    # Should pass all limits
    limits.validate_transaction(3.0, tracker)

    # Should fail per-transaction (even though others would pass)
    with pytest.raises(SpendingLimitExceeded) as exc_info:
        limits.validate_transaction(10.0, tracker)
    assert "per-transaction" in str(exc_info.value)


def test_tracker_get_spent():
    """Test spending calculation by period."""
    tracker = SpendingTracker()
    now = time.time()

    # Add transactions at different times
    tracker.transactions = []

    # Today
    tracker.record(amount=5.0, recipient="0x1", tx_hash="tx1")

    # Manually set timestamp for older transactions
    from agenpay.limits import Transaction

    # 2 days ago
    tracker.transactions.append(Transaction(
        amount=10.0,
        timestamp=now - 172800,
        recipient="0x1",
        tx_hash="tx2",
    ))

    # 10 days ago
    tracker.transactions.append(Transaction(
        amount=20.0,
        timestamp=now - 864000,
        recipient="0x1",
        tx_hash="tx3",
    ))

    # 40 days ago (outside monthly)
    tracker.transactions.append(Transaction(
        amount=50.0,
        timestamp=now - 3456000,
        recipient="0x1",
        tx_hash="tx4",
    ))

    assert tracker.get_spent("daily") == 5.0  # only today's
    assert tracker.get_spent("weekly") == 15.0  # today + 2 days ago
    assert tracker.get_spent("monthly") == 35.0  # today + 2 days + 10 days ago


def test_tracker_persistence():
    """Test saving and loading transactions."""
    with tempfile.TemporaryDirectory() as tmpdir:
        persist_path = Path(tmpdir) / "spending.json"

        # Create tracker and record transactions
        tracker1 = SpendingTracker(persist_path=persist_path)
        tracker1.record(amount=5.0, recipient="0x1", tx_hash="tx1")
        tracker1.record(amount=10.0, recipient="0x2", tx_hash="tx2")

        # Create new tracker loading from same file
        tracker2 = SpendingTracker(persist_path=persist_path)

        assert len(tracker2.transactions) == 2
        assert tracker2.transactions[0].amount == 5.0
        assert tracker2.transactions[1].amount == 10.0


def test_get_remaining():
    """Test getting remaining budget."""
    limits = SpendingLimits(
        per_transaction=5.0,
        daily=20.0,
        weekly=100.0,
    )
    tracker = SpendingTracker()
    tracker.record(amount=8.0, recipient="0x1", tx_hash="tx1")

    remaining = tracker.get_remaining(limits)

    assert remaining["per_transaction"] == 5.0  # per-tx is always full limit
    assert remaining["daily"] == 12.0  # 20 - 8
    assert remaining["daily_spent"] == 8.0
    assert remaining["weekly"] == 92.0  # 100 - 8
    assert remaining["weekly_spent"] == 8.0


def test_clear_history():
    """Test clearing transaction history."""
    tracker = SpendingTracker()
    tracker.record(amount=5.0, recipient="0x1", tx_hash="tx1")
    tracker.record(amount=10.0, recipient="0x2", tx_hash="tx2")

    assert len(tracker.transactions) == 2

    cleared = tracker.clear_history()
    assert cleared == 2
    assert len(tracker.transactions) == 0
