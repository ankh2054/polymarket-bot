# Polymarket Trade Follower - Implementation Plan

## Overview
Create a Python bot that mirrors another user's trades on Polymarket proportionally based on available cash flow.

## Status
**Starting from scratch** - All code needs to be implemented. This plan outlines the complete architecture and implementation steps.

## Authentication Setup
This implementation uses **email/Magic wallet authentication** (signature_type=1):
- ✅ No token allowances required (handled automatically)
- ✅ Simpler setup than MetaMask/EOA wallets
- ✅ Uses delegated signing through Polymarket

**Prerequisites**:
- Polymarket account created with email address
- Private key from your Magic wallet (exported from browser extension or provided programmatically)
- Proxy wallet address (your Polymarket wallet address - shown in account settings)
- **Note**: The private key and funder address are obtained from your Polymarket account/wallet setup

## Core Requirements

### 1. Monitor User Trades (Every 1 minute)
- **Endpoint**: `GET https://data-api.polymarket.com/activity?user={address}` ✅ **UPDATED**
- **Check Frequency**: Every 60 seconds
- **Detection Method**: Track last checked timestamp or transactionHash to identify new trades
- **Storage**: SQLite database to cache processed trades
- **Benefits of /activity endpoint**:
  - ✅ Much more recent data (minutes vs hours)
  - ✅ Includes `asset` field (likely the token_id needed for CLOB orders)
  - ✅ Includes `usdcSize` for cash flow calculations
  - ✅ Includes all necessary fields (title, slug, conditionId, outcomeIndex, etc.)

### 2. Trade Execution Logic
- **BUY Trades**: 
  - Calculate proportional trade size based on cash flow ratio
  - Place buy order via Polymarket CLOB API
  - Track position in database
  
- **SELL Trades**:
  - Check if we own the position (same conditionId + outcomeIndex)
  - If yes: Calculate proportional sell size and execute
  - If no: Skip (can't sell what we don't own)

### 3. Proportional Trade Sizing
- **Formula**: `my_trade_size = (my_cash_flow / target_user_cash_flow) * target_trade_size`
- **Cash Flow Calculation**: 
  - Need to track: USDC balance + current position values
  - Calculate total portfolio value for both users
  - Use ratio to scale trade sizes

### 4. Position Tracking
- Track all positions: `(conditionId, outcomeIndex, quantity)`
- Update on BUY: Add to position
- Update on SELL: Subtract from position (calclate this on percentage basis)
- Store in persistent database

## Architecture Components

### Phase 1: Data Layer
1. **Database Schema (SQLite)**
   ```
   - processed_trades: transactionHash, timestamp, user_address, processed_at,
                       conditionId, outcomeIndex, side, price, size, title, market_slug, asset (token_id)
   - my_positions: conditionId, outcomeIndex, quantity, avg_price, first_bought_at, last_updated
   - trade_log: id, timestamp, conditionId, outcomeIndex, token_id, side, size, price, status
   - cash_flow_snapshots: user_address, timestamp, usdc_balance, portfolio_value
   - token_id_cache: conditionId, outcomeIndex, token_id, cached_at
   ```

2. **Trade Cache**
   - Store all processed trades to avoid duplicates
   - Use transactionHash as unique identifier
   - Store title, market_slug, and asset (token_id) for reference

### Phase 2: Monitoring System
1. **Trade Fetcher Module**
   - Fetches activity from Polymarket Activity API: `GET /activity?user={address}`
   - Only fetch the last 1 hour of trades to prevent data overaload 
   - Filters duplicate trades using transactionHash
   - Stores processed trades in database
   - Extracts and stores title, market_slug, and **asset** (token_id) field
   - Activity endpoint provides much more recent data (minutes vs hours)

2. **Scheduler**
   - Use `time.sleep(60)` loop
   - Run check every 1 minute
   - Handle API errors gracefully (retry logic)

### Phase 3: Cash Flow Calculation
1. **Balance Fetcher**
   - Get USDC balance from wallet (need to research API endpoint)
   - Calculate current position values from active positions
   - Total Portfolio Value = USDC Balance + Sum of (position_quantity * current_price)

2. **Target User Cash Flow**
   - Fetch their recent trades to estimate portfolio size
   - Or track their balance over time if API allows
   - Use recent trade sizes as proxy for available capital

### Phase 4: Order Execution
1. **Token ID Resolution** ✅ **SOLVED (No implementation needed)**
   - Trade data from `/activity` API includes `asset` field which is the token_id!
   - No need to convert `conditionId` + `outcomeIndex` → `token_id`
   - Direct access: `trade['asset']` gives us the token_id for CLOB orders
   - Can still cache in database for reference

2. **Polymarket CLOB API Integration** ([py-clob-client](https://github.com/Polymarket/py-clob-client))
   - **Package**: Install `py-clob-client` from PyPI
   - **Authentication**: 
     - Using: Email/Magic wallet (signature_type=1)
     - Requires: Private key, Chain ID (137 for Polygon), Funder address (proxy wallet)
     - Must call `client.create_or_derive_api_creds()` and `client.set_api_creds()` after initialization
     - **Note**: Email/Magic wallet handles token allowances automatically - no manual setup needed
   - **Order Types**:
     - Market orders: Use `create_market_order()` with `MarketOrderArgs` (amount in USD, FOK)
     - Limit orders: Use `create_order()` with `OrderArgs` (shares at price, GTC)
   - **Required Parameters**: `token_id`, `side` (BUY/SELL), `size` or `amount`, `price` (for limit)
   - **Key Methods**:
     - `client.get_midpoint(token_id)` - Get current market price
     - `client.get_price(token_id, side="BUY")` - Get bid/ask price
     - `client.post_order(signed_order, order_type)` - Submit order
     - `client.get_orders()` - Get open orders
     - `client.cancel(order_id)` / `client.cancel_all()` - Cancel orders
     - `client.get_trades()` - Get user trade history

3. **Order Manager**
   - Use `asset` field from activity data as token_id (no resolution needed)
   - Calculate proportional size
   - Get current market price via `get_midpoint()` or `get_price()`
   - Validate order (check balance, position for sells)
   - Place order via `post_order()`
   - Log result to database
   - Update position tracking
   - Handle order status (check for fills, cancellations)

### Phase 5: Position Management
1. **Position Tracker**
   - Maintain local state of all positions
   - Update on successful trades
   - Query current holdings before executing sells

2. **Validation**
   - Before SELL: Verify we own the position
   - Before BUY: Check we have enough USDC
   - Handle partial fills (may need order status polling)

## Implementation Steps

### Step 1: Database Setup
- Create SQLite database schema
- Helper functions for CRUD operations
- Migration support for schema changes
- Support for title, market_slug, and asset (token_id) fields

### Step 2: Enhanced Trade Monitoring
- Fetch activity from Polymarket Activity API (`/activity` endpoint)
- Filter duplicate trades using transactionHash
- Store processed trades in database
- Extract and store title, market_slug, and asset (token_id)
- Handle timestamp conversion (seconds, not milliseconds)

### Step 3: Cash Flow Calculation
- Function to get my USDC balance
- Function to calculate portfolio value
- Function to estimate target user's cash flow (from recent trade sizes)

### Step 4: Proportional Sizing
- Calculate trade size ratio
- Apply to target trade size
- Handle edge cases (minimum trade size, maximum position limits)

### Step 5: Order Execution Module
- Install `py-clob-client` package
- Implement ClobClient initialization with email/Magic wallet authentication (signature_type=1)
- Note: No token allowance setup needed for email/Magic wallet
- Use `asset` field from `/activity` endpoint as token_id (no conversion needed)
- Implement order placement functions:
  - Market order function (for quick execution)
  - Limit order function (for better price control)
- Add price fetching via `get_midpoint()` or `get_price()`
- Handle order status checking and cancellation

### Step 6: Position Tracking
- Track positions in database
- Update on successful trades
- Query function to check if we own a position

### Step 7: Main Loop
- Scheduler that runs every 60 seconds
- Fetch new trades
- Process each new trade
- Execute orders when appropriate
- Log all actions

### Step 8: Error Handling & Logging
- Comprehensive error handling
- Logging to file and console
- Handle API rate limits
- Handle network failures with retries

### Step 9: Testing
- Test with small amounts first
- Verify trade sizing calculations
- Test position tracking accuracy
- Test sell validation (don't sell positions we don't own)

## Key Questions to Resolve

1. ~~**CLOB API Details**: Need exact endpoint, authentication method, required parameters~~ ✅ **RESOLVED**
   - Use `py-clob-client` package
   - Requires private key, chain_id (137), signature_type, funder address
   - See [py-clob-client GitHub](https://github.com/Polymarket/py-clob-client) for details

2. **Balance API**: How to get USDC balance? Is there an API endpoint?
   - May need to query blockchain directly or check if CLOB client has balance methods
   - Alternative: Estimate from recent trade sizes or portfolio tracking

3. ~~**Order Types**: Market orders vs limit orders? How to get current market price?~~ ✅ **RESOLVED**
   - Market orders: `create_market_order()` with FOK (Fill or Kill)
   - Limit orders: `create_order()` with GTC (Good Till Cancel)
   - Get price: `get_midpoint()` or `get_price(token_id, side="BUY")`

4. ~~**Authentication**: Do we need API keys or wallet private key for signing?~~ ✅ **RESOLVED**
   - Using email/Magic wallet (signature_type=1)
   - Use private key directly in ClobClient initialization
   - Call `create_or_derive_api_creds()` and `set_api_creds()` for API authentication
   - No token allowance setup required (handled automatically)

5. **Rate Limits**: What are Polymarket API rate limits?
   - Need to monitor and implement backoff/retry logic

6. ~~**API Delay**: Data API has 1-2 hour indexing delay~~ ✅ **RESOLVED**
   - Using `/activity` endpoint instead of `/trades`
   - `/activity` endpoint shows trades within minutes (0.4-7 minutes old in testing)
   - Much better real-time tracking than `/trades` endpoint

## Configuration Needed

```python
config = {
    # User info
    'target_user_address': '0xeee92f1cc6d6e0ad0b4ffda20b01cf3678e27ecb',
    
    # CLOB Client Settings
    'clob_host': 'https://clob.polymarket.com',
    'chain_id': 137,  # Polygon
    'private_key': '<your-private-key>',  # Store securely, use env vars
    'funder_address': '<your-proxy-or-smart-wallet-address>',  # From email/Magic wallet
    'signature_type': 1,  # Email/Magic wallet (no token allowances needed)
    
    # Monitoring
    'check_interval_seconds': 60,
    
    # Trading limits
    'min_trade_size_usdc': 1.0,  # Minimum trade size
    'max_position_percentage': 0.2,  # Max % of portfolio per position
    'use_market_orders': True,  # True for market orders, False for limit orders
    
    # Data storage
    'database_path': 'trade_follower.db',
    'log_file': 'trade_follower.log',
    'log_level': 'INFO'
}
```

## Risk Considerations

1. **API Delay**: Using `/activity` endpoint minimizes delay (minutes vs hours), but some delay still exists
2. **Slippage**: Prices may change between detection and execution
3. **API Failures**: Network issues could cause missed trades
4. **Position Mismatch**: Need accurate position tracking to avoid selling wrong positions
5. **Cash Flow Estimation**: Target user's balance estimation may be inaccurate
6. **Partial Fills**: Orders may partially fill, need to track this

## API Endpoints

### Activity Endpoint (Primary)
**Endpoint**: `GET https://data-api.polymarket.com/activity?user={address}`

**Response Fields**:
- `transactionHash` - Unique trade identifier
- `timestamp` - Unix timestamp in seconds
- `conditionId` - Market condition ID
- `outcomeIndex` - Outcome index (0 or 1)
- `side` - "BUY" or "SELL"
- `price` - Trade price (0.0 to 1.0)
- `size` - Number of shares
- `usdcSize` - USD value of the trade
- `asset` - **Token ID** (for CLOB orders) ✅
- `title` - Market question/title
- `slug` - Market slug
- `outcome` - Outcome description (e.g., "Yes", "No", "Up", "Down")

**Benefits**:
- ✅ Near real-time data (minutes old vs hours)
- ✅ Includes token_id in `asset` field - no conversion needed!
- ✅ Includes `usdcSize` for cash flow calculations
- ✅ All necessary fields in one response

## Implementation Dependencies

### Required Python Packages
```bash
pip install py-clob-client requests python-dotenv sqlalchemy python-dateutil
```

### Additional Considerations
- **Token ID Resolution**: ✅ **SOLVED** - `/activity` endpoint provides `asset` field which is the token_id
- **Timestamp Handling**: API returns timestamps in seconds (Unix timestamps), not milliseconds

## Known Issues

### ~~API Indexing Delay~~ ✅ **RESOLVED**
- ✅ Using `/activity` endpoint provides near real-time data (minutes old)
- ✅ Much better than `/trades` endpoint which had 1-2 hour delays
- **Note**: `/activity` endpoint solves the delay issue we initially discovered

## Next Steps

1. ✅ Research Polymarket CLOB API documentation - **RESEARCH COMPLETE** (using py-clob-client)
2. ✅ Research Activity API endpoint - **RESEARCH COMPLETE** (`/activity` endpoint discovered)
3. Create database schema and CRUD operations
4. Implement trade monitoring using `/activity` endpoint
5. Research balance/portfolio API endpoints (or estimate from trades)
6. Implement CLOB client initialization and authentication
7. Implement cash flow calculation
8. Implement order execution module with py-clob-client (email/Magic wallet auth)
9. Implement main loop with scheduler
10. Add comprehensive error handling and logging
11. Test end-to-end with small amounts

## File Structure

All code files need to be created. Current status:

```
polymarket/
├── config.py                    # TODO: Configuration management (env vars)
├── database.py                  # TODO: Database schema and CRUD operations
├── trade_monitor.py             # TODO: Trade fetching using /activity endpoint
├── clob_client.py               # TODO: CLOB API client wrapper
├── cash_flow.py                 # TODO: Cash flow calculation
├── order_executor.py            # TODO: Order execution logic
├── main.py                      # TODO: Main scheduler loop
├── test_trade_monitor.py        # TODO: Test script for trade monitoring
├── .env                         # ✅ Created (contains your credentials)
├── env.example                  # ✅ Created (template file)
├── IMPLEMENTATION_PLAN.md       # ✅ Created (this file)
└── trade_follower.db            # TODO: Will be generated by database.py
```

**Current Status**: Only configuration and planning files exist. All Python code needs to be implemented from scratch.

