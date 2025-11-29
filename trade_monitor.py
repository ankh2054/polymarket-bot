"""Trade monitoring module for Polymarket Trade Follower.

Monitors a target user's trades using the /activity endpoint and saves to database.
"""

import logging
import time
from typing import List, Dict, Any, Optional
from datetime import datetime, timezone, timedelta

import requests
from database import get_db
from config import config

logger = logging.getLogger(__name__)

# API endpoints
DATA_API_BASE = "https://data-api.polymarket.com"

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "polymarket-trade-follower/1.0"})


class TradeMonitor:
    """Monitors a target user's trades for new activity."""
    
    def __init__(self, target_user_address: Optional[str] = None):
        """Initialize trade monitor.
        
        Args:
            target_user_address: Address of user to monitor. Defaults to config value.
        """
        self.target_user_address = target_user_address or config['target_user_address']
        if not self.target_user_address:
            raise ValueError("target_user_address must be provided")
        
        self.db = get_db()
        logger.info(f"Initialized TradeMonitor for {self.target_user_address}")
    
    def fetch_recent_activity(self, hours_back: float = 1.0) -> List[Dict[str, Any]]:
        """Fetch recent activity for the target user.
        
        Fetches all activity and filters to only TRADE activities within the last hour
        to prevent data overload.
        
        Args:
            hours_back: How many hours back to fetch (default: 1 hour)
            
        Returns:
            List of trade activity dictionaries
        """
        # Calculate cutoff timestamp (1 hour ago)
        cutoff_time = datetime.now(timezone.utc) - timedelta(hours=hours_back)
        cutoff_timestamp = int(cutoff_time.timestamp())
        
        try:
            resp = SESSION.get(
                f"{DATA_API_BASE}/activity",
                params={"user": self.target_user_address},
                timeout=15
            )
            resp.raise_for_status()
            activities = resp.json()
            
            if not isinstance(activities, list):
                logger.warning(f"Unexpected response format: {type(activities)}")
                return []
            
            # Filter to only TRADE activities within the last hour
            trades = []
            for activity in activities:
                # Only process TRADE type activities
                if activity.get('type') != 'TRADE':
                    continue
                
                # Filter by timestamp (only last hour)
                timestamp = activity.get('timestamp')
                if not timestamp or timestamp < cutoff_timestamp:
                    continue
                
                trades.append(activity)
            
            logger.debug(f"Fetched {len(trades)} trades from last {hours_back} hour(s) for {self.target_user_address}")
            return trades
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Error fetching activity: {e}")
            return []
    
    def get_new_trades(self) -> List[Dict[str, Any]]:
        """Get new trades that haven't been processed yet.
        
        Returns:
            List of new trade dictionaries, sorted by timestamp (oldest first)
        """
        # Fetch recent trades (last hour)
        activities = self.fetch_recent_activity(hours_back=1.0)
        
        if not activities:
            return []
        
        # Filter out already processed trades
        new_trades = []
        for trade in activities:
            tx_hash = trade.get('transactionHash')
            if not tx_hash:
                logger.warning(f"Trade missing transactionHash: {trade}")
                continue
            
            if not self.db.is_trade_processed(tx_hash):
                new_trades.append(trade)
        
        # Sort by timestamp (oldest first) so we process in order
        new_trades.sort(key=lambda t: t.get('timestamp', 0))
        
        logger.info(f"Found {len(new_trades)} new trades to process")
        return new_trades
    
    def mark_trade_processed(self, trade: Dict[str, Any]):
        """Mark a trade as processed and save to database.
        
        Args:
            trade: Trade dictionary from /activity API
        """
        tx_hash = trade.get('transactionHash')
        if not tx_hash:
            logger.warning(f"Cannot mark trade as processed - no transactionHash: {trade}")
            return
        
        self.db.add_processed_trade(
            transaction_hash=tx_hash,
            timestamp=trade.get('timestamp', 0),
            user_address=self.target_user_address,
            condition_id=trade.get('conditionId'),
            outcome_index=trade.get('outcomeIndex'),
            side=trade.get('side'),
            price=trade.get('price'),
            size=trade.get('size'),
            title=trade.get('title'),
            market_slug=trade.get('slug'),
            asset=trade.get('asset')  # Token ID from activity endpoint
        )
    
    def check_for_new_trades(self) -> List[Dict[str, Any]]:
        """Check for new trades and mark them as processed.
        
        This is the main method to call periodically.
        
        Returns:
            List of new trade dictionaries
        """
        new_trades = self.get_new_trades()
        
        # Mark all new trades as processed
        for trade in new_trades:
            self.mark_trade_processed(trade)
        
        return new_trades
    
    def get_trade_details(self, trade: Dict[str, Any]) -> Dict[str, Any]:
        """Extract and normalize trade details.
        
        Args:
            trade: Raw trade dictionary from /activity API
            
        Returns:
            Normalized trade dictionary with standard fields
        """
        return {
            'transaction_hash': trade.get('transactionHash'),
            'timestamp': trade.get('timestamp'),
            'condition_id': trade.get('conditionId'),
            'outcome_index': trade.get('outcomeIndex'),
            'side': trade.get('side', '').upper(),  # BUY or SELL
            'price': float(trade.get('price', 0)),
            'size': float(trade.get('size', 0)),
            'usdc_size': float(trade.get('usdcSize', 0)),
            'asset': trade.get('asset'),  # Token ID
            'outcome': trade.get('outcome'),
            'title': trade.get('title'),
            'slug': trade.get('slug'),
            'proxy_wallet': trade.get('proxyWallet'),
        }
    
    def format_trade_summary(self, trade: Dict[str, Any]) -> str:
        """Format a trade for logging.
        
        Args:
            trade: Trade dictionary
            
        Returns:
            Formatted string
        """
        details = self.get_trade_details(trade)
        ts = details['timestamp']
        if ts:
            # Timestamps are in seconds
            if ts > 1e12:
                dt = datetime.fromtimestamp(ts / 1000, tz=timezone.utc)
            else:
                dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        else:
            dt = datetime.fromtimestamp(0, tz=timezone.utc)
        
        title_short = (details['title'] or 'N/A')[:50]
        if details.get('title') and len(details['title']) > 50:
            title_short += '...'
        
        return (
            f"{details['side']} | {details['size']:.2f} shares @ ${details['price']:.4f} | "
            f"{details['outcome'] or 'N/A'} | {details.get('slug', 'N/A')} | "
            f"{title_short} | {dt.strftime('%Y-%m-%d %H:%M:%S UTC')}"
        )


def monitor_trades_once(target_user_address: Optional[str] = None) -> List[Dict[str, Any]]:
    """Convenience function to check for new trades once.
    
    Args:
        target_user_address: Address to monitor (optional)
        
    Returns:
        List of new trades
    """
    monitor = TradeMonitor(target_user_address)
    return monitor.check_for_new_trades()


if __name__ == "__main__":
    # Test the trade monitor
    import sys
    
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    try:
        monitor = TradeMonitor()
        new_trades = monitor.check_for_new_trades()
        
        if new_trades:
            print(f"\nFound {len(new_trades)} new trades:")
            for trade in new_trades:
                print(f"  - {monitor.format_trade_summary(trade)}")
        else:
            print("No new trades found.")
            
    except Exception as e:
        logger.error(f"Error: {e}", exc_info=True)
        sys.exit(1)

