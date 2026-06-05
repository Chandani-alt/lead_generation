import logging
import sys

def setup_logger(name: str = "lead_gen"):
    """Setup logger with detailed output"""
    
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)  # ← Set to DEBUG
    
    # Console handler
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(logging.DEBUG)
    
    # Format
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    handler.setFormatter(formatter)
    
    logger.addHandler(handler)
    
    return logger

logger = setup_logger()