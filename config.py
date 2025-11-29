"""Configuration settings for Polymarket Trade Follower.

This module loads configuration from environment variables.
For security, store sensitive values in a .env file (see env.example).

Usage:
    from config import config
    
    print(config['funder_address'])
"""

import os
from typing import Dict, Any
from pathlib import Path

# Try to load from .env file if python-dotenv is installed
try:
    from dotenv import load_dotenv
    # Get the directory where this script is located
    script_dir = Path(__file__).parent.absolute()
    env_path = script_dir / '.env'
    # Load .env file from the same directory as this script
    if env_path.exists():
        load_dotenv(dotenv_path=str(env_path))
    else:
        # Also try current working directory as fallback
        load_dotenv()
except ImportError:
    # If python-dotenv not installed, will just use environment variables
    pass
except Exception as e:
    # If .env file doesn't exist, that's okay - will use environment variables
    pass


def get_config() -> Dict[str, Any]:
    """Load configuration from environment variables."""
    return {
        # CLOB Client Settings
        'clob_host': os.getenv('CLOB_HOST', 'https://clob.polymarket.com'),
        'chain_id': int(os.getenv('CHAIN_ID', '137')),  # Polygon
        'private_key': os.getenv('PRIVATE_KEY', '').strip(),
        'funder_address': os.getenv('FUNDER_ADDRESS', '').strip(),
        'signature_type': int(os.getenv('SIGNATURE_TYPE', '1')),  # Email/Magic wallet
        
        # Target user to follow
        'target_user_address': os.getenv('TARGET_USER_ADDRESS', '').strip(),
        
        # Monitoring settings
        'check_interval_seconds': int(os.getenv('CHECK_INTERVAL_SECONDS', '60')),
        
        # Trading limits
        'min_trade_size_usdc': float(os.getenv('MIN_TRADE_SIZE_USDC', '1.0')),
        'max_position_percentage': float(os.getenv('MAX_POSITION_PERCENTAGE', '0.2')),
        'use_market_orders': os.getenv('USE_MARKET_ORDERS', 'true').lower() == 'true',
        
        # Data storage
        'database_path': os.getenv('DATABASE_PATH', 'trade_follower.db'),
        'log_file': os.getenv('LOG_FILE', 'trade_follower.log'),
        'log_level': os.getenv('LOG_LEVEL', 'INFO'),
    }


def validate_config(config: Dict[str, Any]) -> None:
    """Validate that required configuration values are present."""
    required = [
        'private_key',
        'funder_address',
        'target_user_address'
    ]
    
    missing = [key for key in required if not config.get(key)]
    if missing:
        raise ValueError(
            f"Missing required configuration: {', '.join(missing)}\n"
            f"Please set these in your .env file or environment variables."
        )
    
    # Validate private key format
    if config['private_key'] and not config['private_key'].startswith('0x'):
        raise ValueError("Private key must start with '0x'")
    
    # Validate addresses
    if config['funder_address'] and not config['funder_address'].startswith('0x'):
        raise ValueError("Funder address must start with '0x'")
    
    if config['target_user_address'] and not config['target_user_address'].startswith('0x'):
        raise ValueError("Target user address must start with '0x'")


# Load and validate configuration
config = get_config()

# Only validate if we have values (allows config to be imported before .env is loaded)
if config['private_key'] or config['funder_address'] or config['target_user_address']:
    try:
        validate_config(config)
    except ValueError as e:
        print(f"⚠️  Configuration warning: {e}")


# Export config dict
__all__ = ['config', 'get_config', 'validate_config']

