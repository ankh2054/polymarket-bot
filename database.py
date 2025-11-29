"""Database module for Polymarket Trade Follower.

Handles all database operations including schema creation and CRUD operations
for processed trades, positions, trade log, and cash flow snapshots.
"""

import sqlite3
import logging
from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from contextlib import contextmanager
from config import config

logger = logging.getLogger(__name__)


class Database:
    """Database manager for trade follower."""
    
    def __init__(self, db_path: Optional[str] = None):
        """Initialize database connection.
        
        Args:
            db_path: Path to SQLite database file. Defaults to config value.
        """
        self.db_path = db_path or config['database_path']
        self._init_schema()
    
    @contextmanager
    def _get_connection(self):
        """Context manager for database connections."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Enable column access by name
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            conn.close()
    
    def _init_schema(self):
        """Create database tables if they don't exist."""
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Check if processed_trades table exists for migration
            cursor.execute("""
                SELECT name FROM sqlite_master 
                WHERE type='table' AND name='processed_trades'
            """)
            table_exists = cursor.fetchone() is not None
            
            # Migrate existing table if it exists
            if table_exists:
                cursor.execute("PRAGMA table_info(processed_trades)")
                columns = {row[1] for row in cursor.fetchall()}
                
                # Add title column if missing
                if 'title' not in columns:
                    cursor.execute("ALTER TABLE processed_trades ADD COLUMN title TEXT")
                    logger.info("Added 'title' column to processed_trades")
                
                # Add market_slug column if missing
                if 'market_slug' not in columns:
                    cursor.execute("ALTER TABLE processed_trades ADD COLUMN market_slug TEXT")
                    logger.info("Added 'market_slug' column to processed_trades")
                
                # Add asset column if missing
                if 'asset' not in columns:
                    cursor.execute("ALTER TABLE processed_trades ADD COLUMN asset TEXT")
                    logger.info("Added 'asset' column to processed_trades")
            
            # processed_trades: Track trades we've already processed
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS processed_trades (
                    transaction_hash TEXT PRIMARY KEY,
                    timestamp INTEGER NOT NULL,
                    user_address TEXT NOT NULL,
                    processed_at INTEGER NOT NULL,
                    condition_id TEXT,
                    outcome_index INTEGER,
                    side TEXT,
                    price REAL,
                    size REAL,
                    title TEXT,
                    market_slug TEXT,
                    asset TEXT
                )
            """)
            
            # my_positions: Track our current positions
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS my_positions (
                    condition_id TEXT NOT NULL,
                    outcome_index INTEGER NOT NULL,
                    quantity REAL NOT NULL,
                    avg_price REAL NOT NULL,
                    first_bought_at INTEGER NOT NULL,
                    last_updated INTEGER NOT NULL,
                    PRIMARY KEY (condition_id, outcome_index)
                )
            """)
            
            # trade_log: Log of all trades we execute
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS trade_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    timestamp INTEGER NOT NULL,
                    condition_id TEXT NOT NULL,
                    outcome_index INTEGER NOT NULL,
                    token_id TEXT,
                    side TEXT NOT NULL,
                    size REAL NOT NULL,
                    price REAL NOT NULL,
                    status TEXT NOT NULL,
                    transaction_hash TEXT,
                    error_message TEXT,
                    created_at INTEGER NOT NULL
                )
            """)
            
            # cash_flow_snapshots: Track portfolio values over time
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS cash_flow_snapshots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_address TEXT NOT NULL,
                    timestamp INTEGER NOT NULL,
                    usdc_balance REAL,
                    portfolio_value REAL,
                    notes TEXT
                )
            """)
            
            # token_id_cache: Cache conditionId + outcomeIndex -> token_id mappings
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS token_id_cache (
                    condition_id TEXT NOT NULL,
                    outcome_index INTEGER NOT NULL,
                    token_id TEXT NOT NULL,
                    cached_at INTEGER NOT NULL,
                    PRIMARY KEY (condition_id, outcome_index)
                )
            """)
            
            # Create indexes for faster queries
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_processed_trades_timestamp 
                ON processed_trades(timestamp)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_processed_trades_user 
                ON processed_trades(user_address, timestamp)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_trade_log_timestamp 
                ON trade_log(timestamp)
            """)
            
            cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_trade_log_status 
                ON trade_log(status)
            """)
            
            conn.commit()
            logger.info(f"Database schema initialized at {self.db_path}")
    
    # ==================== Processed Trades ====================
    
    def is_trade_processed(self, transaction_hash: str) -> bool:
        """Check if a trade has already been processed.
        
        Args:
            transaction_hash: Transaction hash to check
            
        Returns:
            True if trade has been processed, False otherwise
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT 1 FROM processed_trades WHERE transaction_hash = ?",
                (transaction_hash,)
            )
            return cursor.fetchone() is not None
    
    def add_processed_trade(
        self,
        transaction_hash: str,
        timestamp: int,
        user_address: str,
        condition_id: Optional[str] = None,
        outcome_index: Optional[int] = None,
        side: Optional[str] = None,
        price: Optional[float] = None,
        size: Optional[float] = None,
        title: Optional[str] = None,
        market_slug: Optional[str] = None,
        asset: Optional[str] = None
    ):
        """Add a trade to processed_trades table.
        
        Args:
            transaction_hash: Unique transaction hash
            timestamp: Trade timestamp (Unix timestamp in seconds)
            user_address: Address of user who made the trade
            condition_id: Market condition ID
            outcome_index: Outcome index
            side: BUY or SELL
            price: Trade price
            size: Trade size
            title: Market title
            market_slug: Market slug
            asset: Token ID (asset field from /activity endpoint)
        """
        processed_at = int(datetime.now(timezone.utc).timestamp())
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO processed_trades 
                (transaction_hash, timestamp, user_address, processed_at,
                 condition_id, outcome_index, side, price, size, title, market_slug, asset)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (transaction_hash, timestamp, user_address, processed_at,
                  condition_id, outcome_index, side, price, size, title, market_slug, asset))
            logger.debug(f"Added processed trade: {transaction_hash}")
    
    def get_last_processed_timestamp(self, user_address: str) -> Optional[int]:
        """Get the timestamp of the last processed trade for a user.
        
        Args:
            user_address: User address to check
            
        Returns:
            Last processed timestamp in seconds, or None if no trades
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT MAX(timestamp) as max_timestamp 
                FROM processed_trades 
                WHERE user_address = ?
            """, (user_address,))
            result = cursor.fetchone()
            return result['max_timestamp'] if result and result['max_timestamp'] else None
    
    # ==================== Positions ====================
    
    def get_position(
        self,
        condition_id: str,
        outcome_index: int
    ) -> Optional[Dict[str, Any]]:
        """Get current position for a specific condition and outcome.
        
        Args:
            condition_id: Market condition ID
            outcome_index: Outcome index
            
        Returns:
            Position dict or None if position doesn't exist
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT condition_id, outcome_index, quantity, avg_price,
                       first_bought_at, last_updated
                FROM my_positions
                WHERE condition_id = ? AND outcome_index = ?
            """, (condition_id, outcome_index))
            row = cursor.fetchone()
            if row:
                return dict(row)
            return None
    
    def update_position(
        self,
        condition_id: str,
        outcome_index: int,
        quantity_delta: float,
        price: float
    ):
        """Update position after a trade.
        
        Args:
            condition_id: Market condition ID
            outcome_index: Outcome index
            quantity_delta: Change in quantity (positive for BUY, negative for SELL)
            price: Price of the trade
        """
        now = int(datetime.now(timezone.utc).timestamp())
        with self._get_connection() as conn:
            cursor = conn.cursor()
            
            # Get existing position
            existing = self.get_position(condition_id, outcome_index)
            
            if existing:
                current_quantity = existing['quantity']
                current_avg_price = existing['avg_price']
                new_quantity = current_quantity + quantity_delta
                
                # Update average price if buying
                if quantity_delta > 0:
                    total_cost = (current_quantity * current_avg_price) + (quantity_delta * price)
                    new_avg_price = total_cost / new_quantity if new_quantity > 0 else price
                else:
                    new_avg_price = current_avg_price
                
                if new_quantity <= 0:
                    # Position closed or reversed - remove from positions
                    cursor.execute("""
                        DELETE FROM my_positions
                        WHERE condition_id = ? AND outcome_index = ?
                    """, (condition_id, outcome_index))
                else:
                    # Update position
                    cursor.execute("""
                        UPDATE my_positions
                        SET quantity = ?, avg_price = ?, last_updated = ?
                        WHERE condition_id = ? AND outcome_index = ?
                    """, (new_quantity, new_avg_price, now, condition_id, outcome_index))
            else:
                # New position
                if quantity_delta > 0:
                    cursor.execute("""
                        INSERT INTO my_positions
                        (condition_id, outcome_index, quantity, avg_price,
                         first_bought_at, last_updated)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (condition_id, outcome_index, quantity_delta, price, now, now))
            
            logger.debug(f"Updated position: {condition_id}/{outcome_index}, delta: {quantity_delta}")
    
    def get_all_positions(self) -> List[Dict[str, Any]]:
        """Get all current positions.
        
        Returns:
            List of position dicts
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT condition_id, outcome_index, quantity, avg_price,
                       first_bought_at, last_updated
                FROM my_positions
                WHERE quantity > 0
                ORDER BY last_updated DESC
            """)
            return [dict(row) for row in cursor.fetchall()]
    
    def has_position(self, condition_id: str, outcome_index: int) -> bool:
        """Check if we have a position.
        
        Args:
            condition_id: Market condition ID
            outcome_index: Outcome index
            
        Returns:
            True if we have a position, False otherwise
        """
        position = self.get_position(condition_id, outcome_index)
        return position is not None and position['quantity'] > 0
    
    # ==================== Trade Log ====================
    
    def log_trade(
        self,
        condition_id: str,
        outcome_index: int,
        side: str,
        size: float,
        price: float,
        status: str,
        token_id: Optional[str] = None,
        transaction_hash: Optional[str] = None,
        error_message: Optional[str] = None
    ) -> int:
        """Log a trade execution attempt.
        
        Args:
            condition_id: Market condition ID
            outcome_index: Outcome index
            side: BUY or SELL
            size: Trade size
            price: Trade price
            status: SUCCESS, FAILED, PENDING, etc.
            token_id: Token ID used
            transaction_hash: Transaction hash if available
            error_message: Error message if failed
            
        Returns:
            Trade log ID
        """
        now = int(datetime.now(timezone.utc).timestamp())
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO trade_log
                (timestamp, condition_id, outcome_index, token_id, side,
                 size, price, status, transaction_hash, error_message, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (now, condition_id, outcome_index, token_id, side, size, price,
                  status, transaction_hash, error_message, now))
            logger.info(f"Logged trade: {side} {size} @ {price} - {status}")
            return cursor.lastrowid
    
    def get_trade_log(
        self,
        limit: int = 100,
        status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Get trade log entries.
        
        Args:
            limit: Maximum number of entries to return
            status: Filter by status (optional)
            
        Returns:
            List of trade log entries
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            if status:
                cursor.execute("""
                    SELECT * FROM trade_log
                    WHERE status = ?
                    ORDER BY created_at DESC
                    LIMIT ?
                """, (status, limit))
            else:
                cursor.execute("""
                    SELECT * FROM trade_log
                    ORDER BY created_at DESC
                    LIMIT ?
                """, (limit,))
            return [dict(row) for row in cursor.fetchall()]
    
    # ==================== Cash Flow Snapshots ====================
    
    def add_cash_flow_snapshot(
        self,
        user_address: str,
        usdc_balance: Optional[float] = None,
        portfolio_value: Optional[float] = None,
        notes: Optional[str] = None
    ):
        """Add a cash flow snapshot.
        
        Args:
            user_address: User address
            usdc_balance: USDC balance
            portfolio_value: Total portfolio value
            notes: Optional notes
        """
        now = int(datetime.now(timezone.utc).timestamp())
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT INTO cash_flow_snapshots
                (user_address, timestamp, usdc_balance, portfolio_value, notes)
                VALUES (?, ?, ?, ?, ?)
            """, (user_address, now, usdc_balance, portfolio_value, notes))
    
    def get_latest_cash_flow(
        self,
        user_address: str
    ) -> Optional[Dict[str, Any]]:
        """Get latest cash flow snapshot for a user.
        
        Args:
            user_address: User address
            
        Returns:
            Latest cash flow snapshot or None
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT * FROM cash_flow_snapshots
                WHERE user_address = ?
                ORDER BY timestamp DESC
                LIMIT 1
            """, (user_address,))
            row = cursor.fetchone()
            return dict(row) if row else None
    
    # ==================== Token ID Cache ====================
    
    def cache_token_id(
        self,
        condition_id: str,
        outcome_index: int,
        token_id: str
    ):
        """Cache token_id for conditionId + outcomeIndex.
        
        Args:
            condition_id: Market condition ID
            outcome_index: Outcome index
            token_id: Token ID to cache
        """
        now = int(datetime.now(timezone.utc).timestamp())
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO token_id_cache
                (condition_id, outcome_index, token_id, cached_at)
                VALUES (?, ?, ?, ?)
            """, (condition_id, outcome_index, token_id, now))
    
    def get_cached_token_id(
        self,
        condition_id: str,
        outcome_index: int
    ) -> Optional[str]:
        """Get cached token_id for conditionId + outcomeIndex.
        
        Args:
            condition_id: Market condition ID
            outcome_index: Outcome index
            
        Returns:
            Cached token_id or None
        """
        with self._get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT token_id FROM token_id_cache
                WHERE condition_id = ? AND outcome_index = ?
            """, (condition_id, outcome_index))
            row = cursor.fetchone()
            return row['token_id'] if row else None


# Global database instance
_db_instance: Optional[Database] = None


def get_db() -> Database:
    """Get global database instance."""
    global _db_instance
    if _db_instance is None:
        _db_instance = Database()
    return _db_instance

