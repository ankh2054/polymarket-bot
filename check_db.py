#!/usr/bin/env python3
"""Quick database inspection script.

Shows useful SQLite queries to check the database contents.
"""

import sqlite3
from datetime import datetime, timezone
from config import config

db_path = config['database_path']

print("="*60)
print("Database Inspection")
print("="*60)
print(f"Database: {db_path}\n")

conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row
cursor = conn.cursor()

# 1. Count of processed trades
cursor.execute('SELECT COUNT(*) as count FROM processed_trades')
count = cursor.fetchone()['count']
print(f"Total processed trades: {count}")

if count > 0:
    # 2. Recent trades
    print("\n" + "-"*60)
    print("Recent 10 trades:")
    print("-"*60)
    cursor.execute('''
        SELECT transaction_hash, timestamp, side, size, price, title, market_slug, asset
        FROM processed_trades
        ORDER BY timestamp DESC
        LIMIT 10
    ''')
    
    for row in cursor.fetchall():
        ts = row['timestamp']
        dt = datetime.fromtimestamp(ts, tz=timezone.utc)
        title = (row['title'] or 'N/A')[:50]
        asset = (row['asset'] or 'N/A')[:20] + '...' if row['asset'] else 'N/A'
        
        print(f"\n{dt.strftime('%Y-%m-%d %H:%M:%S UTC')}")
        print(f"  Side: {row['side']}")
        print(f"  Size: {row['size']:.2f} shares @ ${row['price']:.4f}")
        print(f"  Title: {title}")
        print(f"  Slug: {row['market_slug'] or 'N/A'}")
        print(f"  Asset: {asset}")
        print(f"  Hash: {row['transaction_hash'][:30]}...")

# 3. Summary by side
print("\n" + "-"*60)
print("Trade Summary:")
print("-"*60)
cursor.execute('''
    SELECT side, COUNT(*) as count, SUM(size * price) as total_usd
    FROM processed_trades
    GROUP BY side
''')
for row in cursor.fetchall():
    print(f"  {row['side']}: {row['count']} trades, ${row['total_usd']:.2f} total")

# 4. Trades by market
print("\n" + "-"*60)
print("Top 5 markets by trade count:")
print("-"*60)
cursor.execute('''
    SELECT market_slug, title, COUNT(*) as count
    FROM processed_trades
    WHERE market_slug IS NOT NULL
    GROUP BY market_slug
    ORDER BY count DESC
    LIMIT 5
''')
for row in cursor.fetchall():
    title = (row['title'] or 'N/A')[:50]
    print(f"  {row['market_slug']}: {row['count']} trades")
    print(f"    {title}")

conn.close()

print("\n" + "="*60)
print("SQLite Commands to Run Manually:")
print("="*60)
print(f"\n# Open database:")
print(f"sqlite3 {db_path}\n")
print("# Count all trades:")
print("SELECT COUNT(*) FROM processed_trades;\n")
print("# Show recent trades:")
print("SELECT timestamp, side, size, price, title FROM processed_trades ORDER BY timestamp DESC LIMIT 10;\n")
print("# Show all columns for a trade:")
print("SELECT * FROM processed_trades WHERE transaction_hash = '<hash>';\n")
print("# Show trades by side:")
print("SELECT side, COUNT(*) FROM processed_trades GROUP BY side;\n")
print("# Show trades in last hour:")
print(f"SELECT * FROM processed_trades WHERE timestamp > {int(datetime.now(timezone.utc).timestamp()) - 3600} ORDER BY timestamp DESC;\n")

