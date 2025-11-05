"""
Utility Functions - Logging, parsing, and deduplication helpers
"""

import os
import json
import logging
from typing import Set
from datetime import datetime


def setup_logging(debug: bool = False) -> logging.Logger:
    """
    Setup logging configuration.
    
    Args:
        debug: Enable debug logging
        
    Returns:
        Logger instance
    """
    log_level = logging.DEBUG if debug else logging.INFO
    
    # Create logs directory if it doesn't exist
    os.makedirs('logs', exist_ok=True)
    
    # Configure logging
    log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    date_format = '%Y-%m-%d %H:%M:%S'
    
    # File handler
    log_file = f'logs/careersync_{datetime.now().strftime("%Y%m%d")}.log'
    file_handler = logging.FileHandler(log_file, encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(log_format, date_format))
    
    # Console handler (only INFO and above)
    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(logging.Formatter(log_format, date_format))
    
    # Root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)
    root_logger.addHandler(file_handler)
    root_logger.addHandler(console_handler)
    
    # Suppress noisy third-party loggers
    logging.getLogger('googleapiclient').setLevel(logging.WARNING)
    logging.getLogger('google.auth').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    
    return logging.getLogger(__name__)


def load_processed_emails(file_path: str = 'data/processed_emails.json') -> Set[str]:
    """
    Load set of processed email IDs from file.
    
    Args:
        file_path: Path to the processed emails file
        
    Returns:
        Set of email IDs
    """
    if os.path.exists(file_path):
        try:
            with open(file_path, 'r') as f:
                data = json.load(f)
                return set(data.get('processed_ids', []))
        except Exception as e:
            logging.error(f"Error loading processed emails: {e}")
            return set()
    return set()


def save_processed_emails(email_ids: Set[str], 
                         file_path: str = 'data/processed_emails.json') -> bool:
    """
    Save set of processed email IDs to file.
    
    Args:
        email_ids: Set of email IDs
        file_path: Path to save the file
        
    Returns:
        True if successful, False otherwise
    """
    try:
        # Create data directory if it doesn't exist
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        data = {
            'processed_ids': list(email_ids),
            'last_updated': datetime.now().isoformat(),
            'count': len(email_ids)
        }
        
        with open(file_path, 'w') as f:
            json.dump(data, f, indent=2)
        
        return True
    except Exception as e:
        logging.error(f"Error saving processed emails: {e}")
        return False


def clean_text(text: str) -> str:
    """
    Clean and normalize text.
    
    Args:
        text: Text to clean
        
    Returns:
        Cleaned text
    """
    import re
    
    # Remove extra whitespace
    text = re.sub(r'\s+', ' ', text)
    
    # Remove HTML tags
    text = re.sub(r'<[^>]+>', '', text)
    
    # Remove URLs (keep only meeting links)
    # text = re.sub(r'http[s]?://(?!.*(?:zoom|meet|teams|webex))[^\s]+', '', text)
    
    # Decode common HTML entities
    text = text.replace('&nbsp;', ' ')
    text = text.replace('&amp;', '&')
    text = text.replace('&lt;', '<')
    text = text.replace('&gt;', '>')
    text = text.replace('&quot;', '"')
    
    return text.strip()


def format_datetime(dt: datetime) -> str:
    """
    Format datetime for display.
    
    Args:
        dt: Datetime object
        
    Returns:
        Formatted string
    """
    return dt.strftime('%Y-%m-%d %H:%M')


def is_business_hours(dt: datetime) -> bool:
    """
    Check if datetime is within business hours (9 AM - 6 PM, Mon-Fri).
    
    Args:
        dt: Datetime object
        
    Returns:
        True if business hours, False otherwise
    """
    # Monday = 0, Sunday = 6
    if dt.weekday() >= 5:  # Saturday or Sunday
        return False
    
    hour = dt.hour
    if hour < 9 or hour >= 18:
        return False
    
    return True


def truncate_text(text: str, max_length: int = 100, 
                 suffix: str = '...') -> str:
    """
    Truncate text to maximum length.
    
    Args:
        text: Text to truncate
        max_length: Maximum length
        suffix: Suffix to add if truncated
        
    Returns:
        Truncated text
    """
    if len(text) <= max_length:
        return text
    
    return text[:max_length - len(suffix)] + suffix


def validate_config() -> bool:
    """
    Validate that required configuration files exist.
    
    Returns:
        True if valid, False otherwise
    """
    required_files = [
        'config/credentials.json',
    ]
    
    missing = []
    for file_path in required_files:
        if not os.path.exists(file_path):
            missing.append(file_path)
    
    if missing:
        logging.error("Missing required configuration files:")
        for file_path in missing:
            logging.error(f"  - {file_path}")
        return False
    
    return True


def print_banner():
    """Print application banner."""
    banner = """
    ╔═══════════════════════════════════════════════════════════╗
    ║                                                           ║
    ║              🧠 TaskManager                              ║
    ║                                                           ║
    ║     Automatically organize career emails into tasks       ║
    ║                                                           ║
    ╚═══════════════════════════════════════════════════════════╝
    """
    print(banner)


def get_stats(processed_ids: Set[str]) -> dict:
    """
    Get statistics about processed emails.
    
    Args:
        processed_ids: Set of processed email IDs
        
    Returns:
        Dictionary with statistics
    """
    return {
        'total_processed': len(processed_ids),
        'last_run': datetime.now().isoformat(),
    }
