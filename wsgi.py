"""
WSGI entry point for production deployment with Gunicorn.
"""

import os
import sys
from app import create_app
from logging_config import get_logger

# Ensure the application directory is in the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

logger = get_logger(__name__)

# Create Flask application
app = create_app()

# Register a health check endpoint
@app.route("/health")
def health_check():
    """Health check endpoint for load balancers."""
    return {"status": "healthy"}, 200

if __name__ == "__main__":
    logger.info("WSGI application started")
    app.run()
