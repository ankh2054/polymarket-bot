#!/usr/bin/env python3
"""Continuous trade monitoring script.

Monitors a target user's trades every minute and saves new trades to database.
"""

import sys
import time
import logging
import signal
from datetime import datetime, timezone

from config import config
from database import get_db
from trade_monitor import TradeMonitor

# Set up logging
logging.basicConfig(
    level=getattr(logging, config.get('log_level', 'INFO')),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(config['log_file'])
    ]
)

logger = logging.getLogger(__name__)

# Global flag for graceful shutdown
running = True


def signal_handler(sig, frame):
    """Handle shutdown signals gracefully."""
    global running
    logger.info("Received shutdown signal, stopping monitor...")
    running = False


def main():
    """Main monitoring loop."""
    # Register signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    target_address = config.get('target_user_address')
    if not target_address:
        logger.error("Target user address not configured!")
        logger.error("Please set TARGET_USER_ADDRESS in your .env file")
        sys.exit(1)
    
    check_interval = config.get('check_interval_seconds', 60)
    
    logger.info("="*60)
    logger.info("Polymarket Trade Monitor - Starting")
    logger.info("="*60)
    logger.info(f"Target user: {target_address}")
    logger.info(f"Check interval: {check_interval} seconds")
    logger.info(f"Database: {config['database_path']}")
    logger.info("Press Ctrl+C to stop")
    logger.info("="*60)
    
    try:
        monitor = TradeMonitor(target_address)
        db = get_db()
        
        # Show initial status
        last_timestamp = db.get_last_processed_timestamp(target_address)
        if last_timestamp:
            dt = datetime.fromtimestamp(last_timestamp, tz=timezone.utc)
            logger.info(f"Last processed trade: {dt.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        else:
            logger.info("No previous trades found - will process all trades from last hour")
        
        logger.info(f"\nStarting monitoring loop (checking every {check_interval} seconds)...\n")
        
        cycle_count = 0
        
        while running:
            cycle_count += 1
            cycle_start = datetime.now(timezone.utc)
            
            try:
                logger.info(f"[Cycle {cycle_count}] Checking for new trades...")
                
                new_trades = monitor.check_for_new_trades()
                
                if new_trades:
                    logger.info(f"✅ Found {len(new_trades)} new trade(s):")
                    for trade in new_trades:
                        summary = monitor.format_trade_summary(trade)
                        logger.info(f"   - {summary}")
                else:
                    logger.info("ℹ️  No new trades found")
                
                # Show current status
                last_timestamp = db.get_last_processed_timestamp(target_address)
                if last_timestamp:
                    dt = datetime.fromtimestamp(last_timestamp, tz=timezone.utc)
                    age_seconds = int((datetime.now(timezone.utc) - dt).total_seconds())
                    logger.info(f"   Last trade was {age_seconds // 60} minutes ago")
                
            except Exception as e:
                logger.error(f"❌ Error in monitoring cycle: {e}", exc_info=True)
            
            # Calculate sleep time (account for processing time)
            cycle_duration = (datetime.now(timezone.utc) - cycle_start).total_seconds()
            sleep_time = max(0, check_interval - cycle_duration)
            
            if running and sleep_time > 0:
                logger.debug(f"Sleeping for {sleep_time:.1f} seconds until next check...\n")
                time.sleep(sleep_time)
        
        logger.info("\n" + "="*60)
        logger.info("Monitor stopped gracefully")
        logger.info("="*60)
        
    except KeyboardInterrupt:
        logger.info("\nReceived keyboard interrupt, shutting down...")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()

