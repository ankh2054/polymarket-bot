#!/usr/bin/env python3
"""Test script for trade monitoring functionality.

This script tests:
1. Database initialization
2. Trade fetching from Polymarket Activity API
3. Trade detection and processing
4. Database storage

Usage:
    python test_trade_monitor.py
"""

import sys
import logging
from datetime import datetime, timezone
from config import config
from database import get_db
from trade_monitor import TradeMonitor

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler('test_trade_monitor.log')
    ]
)

logger = logging.getLogger(__name__)


def test_database():
    """Test database initialization and basic operations."""
    print("\n" + "="*60)
    print("Testing Database...")
    print("="*60)
    
    try:
        db = get_db()
        print("✅ Database initialized successfully")
        
        # Test: Check if we can query the database
        positions = db.get_all_positions()
        print(f"✅ Current positions: {len(positions)}")
        
        # Test: Check processed trades
        if config.get('target_user_address'):
            last_timestamp = db.get_last_processed_timestamp(config['target_user_address'])
            if last_timestamp:
                dt = datetime.fromtimestamp(last_timestamp, tz=timezone.utc)
                print(f"✅ Last processed trade timestamp: {dt.strftime('%Y-%m-%d %H:%M:%S UTC')}")
            else:
                print("ℹ️  No processed trades yet (first run)")
        
        return True
    except Exception as e:
        logger.error(f"❌ Database test failed: {e}", exc_info=True)
        return False


def test_activity_fetching():
    """Test fetching activity from API."""
    print("\n" + "="*60)
    print("Testing Activity Fetching...")
    print("="*60)
    
    target_address = config.get('target_user_address')
    if not target_address:
        print("❌ Target user address not configured")
        return False
    
    print(f"Target user: {target_address}")
    
    try:
        monitor = TradeMonitor(target_address)
        print("✅ TradeMonitor initialized")
        
        # Fetch recent activity (last hour)
        print("\nFetching recent activity (last hour)...")
        activities = monitor.fetch_recent_activity(hours_back=1.0)
        
        if not activities:
            print("⚠️  No trade activities found in last hour")
            return True
        
        print(f"✅ Fetched {len(activities)} trade activities")
        
        # Display first few trades
        print("\n" + "-"*60)
        print("Sample trades:")
        print("-"*60)
        
        for i, trade in enumerate(activities[:5], 1):
            details = monitor.get_trade_details(trade)
            ts = details['timestamp']
            if ts:
                if ts > 1e12:
                    dt = datetime.fromtimestamp(ts / 1000, tz=timezone.utc)
                else:
                    dt = datetime.fromtimestamp(ts, tz=timezone.utc)
            else:
                dt = datetime.fromtimestamp(0, tz=timezone.utc)
            
            print(f"\n{i}. Trade #{i}")
            print(f"   Transaction: {details['transaction_hash'][:20]}...")
            print(f"   Time: {dt.strftime('%Y-%m-%d %H:%M:%S UTC')}")
            print(f"   Side: {details['side']}")
            print(f"   Size: {details['size']:.2f} shares")
            print(f"   USDC Size: ${details['usdc_size']:.2f}")
            print(f"   Price: ${details['price']:.4f}")
            print(f"   Market: {details.get('slug', 'N/A')}")
            print(f"   Title: {details.get('title', 'N/A')[:60]}...")
            print(f"   Outcome: {details['outcome'] or 'N/A'}")
            print(f"   Asset (token_id): {details.get('asset', 'N/A')[:30]}...")
            print(f"   Condition ID: {details['condition_id'][:20]}...")
        
        return True
    except Exception as e:
        logger.error(f"❌ Activity fetching test failed: {e}", exc_info=True)
        return False


def test_trade_detection():
    """Test detecting new trades."""
    print("\n" + "="*60)
    print("Testing Trade Detection & Storage...")
    print("="*60)
    
    target_address = config.get('target_user_address')
    if not target_address:
        print("❌ Target user address not configured")
        return False
    
    try:
        monitor = TradeMonitor(target_address)
        
        print("Checking for new trades...")
        new_trades = monitor.check_for_new_trades()
        
        if not new_trades:
            print("ℹ️  No new trades detected (all trades already processed)")
            print("   This is expected on subsequent runs.")
        else:
            print(f"✅ Found {len(new_trades)} new trades!")
            print("\n" + "-"*60)
            print("New trades:")
            print("-"*60)
            
            for i, trade in enumerate(new_trades, 1):
                summary = monitor.format_trade_summary(trade)
                print(f"{i}. {summary}")
        
        # Show some statistics
        db = get_db()
        last_timestamp = db.get_last_processed_timestamp(target_address)
        if last_timestamp:
            # Timestamps are in seconds
            dt = datetime.fromtimestamp(last_timestamp, tz=timezone.utc)
            print(f"\n✅ Last processed trade: {dt.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        
        return True
    except Exception as e:
        logger.error(f"❌ Trade detection test failed: {e}", exc_info=True)
        return False


def main():
    """Run all tests."""
    print("\n" + "="*60)
    print("Polymarket Trade Monitor - Test Suite")
    print("="*60)
    
    # Check configuration
    print("\nConfiguration:")
    print(f"  Database: {config.get('database_path', 'N/A')}")
    print(f"  Target User: {config.get('target_user_address', 'NOT SET')}")
    
    if not config.get('target_user_address'):
        print("\n❌ ERROR: Target user address not configured!")
        print("   Please set TARGET_USER_ADDRESS in your .env file")
        sys.exit(1)
    
    results = []
    
    # Run tests
    results.append(("Database", test_database()))
    results.append(("Activity Fetching", test_activity_fetching()))
    results.append(("Trade Detection & Storage", test_trade_detection()))
    
    # Summary
    print("\n" + "="*60)
    print("Test Summary")
    print("="*60)
    
    for test_name, passed in results:
        status = "✅ PASSED" if passed else "❌ FAILED"
        print(f"{test_name}: {status}")
    
    all_passed = all(result[1] for result in results)
    
    if all_passed:
        print("\n🎉 All tests passed!")
        return 0
    else:
        print("\n⚠️  Some tests failed. Check logs for details.")
        return 1


if __name__ == "__main__":
    sys.exit(main())

