# SQLite Database Commands Reference

Quick reference for checking the trade follower database.

## Open Database

```bash
sqlite3 trade_follower.db
```

## Basic Queries

### Count all processed trades
```sql
SELECT COUNT(*) FROM processed_trades;
```

### Show recent trades (last 10)
```sql
SELECT 
    datetime(timestamp, 'unixepoch', 'utc') as time,
    side,
    size,
    price,
    title,
    market_slug
FROM processed_trades 
ORDER BY timestamp DESC 
LIMIT 10;
```

### Show all columns for a specific trade
```sql
SELECT * FROM processed_trades 
WHERE transaction_hash = '0x...';
```

### Show trades by side (BUY/SELL)
```sql
SELECT 
    side, 
    COUNT(*) as count,
    SUM(size * price) as total_usd
FROM processed_trades 
GROUP BY side;
```

### Show trades from last hour
```sql
SELECT 
    datetime(timestamp, 'unixepoch', 'utc') as time,
    side,
    size,
    price,
    title
FROM processed_trades 
WHERE timestamp > strftime('%s', 'now', '-1 hour')
ORDER BY timestamp DESC;
```

### Show trades by market
```sql
SELECT 
    market_slug,
    COUNT(*) as trade_count,
    SUM(size * price) as total_value
FROM processed_trades 
WHERE market_slug IS NOT NULL
GROUP BY market_slug
ORDER BY trade_count DESC;
```

### Show all trades for a specific market
```sql
SELECT 
    datetime(timestamp, 'unixepoch', 'utc') as time,
    side,
    size,
    price
FROM processed_trades 
WHERE market_slug = 'will-bitcoin-be-above-90000'
ORDER BY timestamp DESC;
```

### Show token IDs (assets) used
```sql
SELECT DISTINCT 
    asset,
    condition_id,
    outcome_index,
    COUNT(*) as trade_count
FROM processed_trades 
WHERE asset IS NOT NULL
GROUP BY asset
ORDER BY trade_count DESC;
```

### Show today's trades
```sql
SELECT 
    datetime(timestamp, 'unixepoch', 'utc') as time,
    side,
    size,
    price,
    title
FROM processed_trades 
WHERE timestamp > strftime('%s', 'now', 'start of day')
ORDER BY timestamp DESC;
```

### Show trades with full details
```sql
SELECT 
    transaction_hash,
    datetime(timestamp, 'unixepoch', 'utc') as time,
    side,
    size,
    price,
    title,
    market_slug,
    asset as token_id,
    condition_id,
    outcome_index
FROM processed_trades 
ORDER BY timestamp DESC;
```

## Check Table Schema

```sql
.schema processed_trades
```

```sql
.schema my_positions
```

```sql
.schema trade_log
```

## Useful SQLite Commands

### Exit SQLite
```
.quit
```

### Show all tables
```sql
.tables
```

### Show table info
```sql
PRAGMA table_info(processed_trades);
```

### Export to CSV
```sql
.headers on
.mode csv
.output trades.csv
SELECT * FROM processed_trades;
.output stdout
```

### Count rows in each table
```sql
SELECT 
    'processed_trades' as table_name, COUNT(*) as rows FROM processed_trades
UNION ALL
SELECT 'my_positions', COUNT(*) FROM my_positions
UNION ALL
SELECT 'trade_log', COUNT(*) FROM trade_log
UNION ALL
SELECT 'cash_flow_snapshots', COUNT(*) FROM cash_flow_snapshots
UNION ALL
SELECT 'token_id_cache', COUNT(*) FROM token_id_cache;
```

## Quick Python Script

You can also use the provided `check_db.py` script:

```bash
python3 check_db.py
```

This will show:
- Total trade count
- Recent 10 trades with details
- Summary by side
- Top markets by trade count

