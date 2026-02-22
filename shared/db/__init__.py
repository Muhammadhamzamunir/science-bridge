"""
ScienceBridge MongoDB Shared Module

This module provides a unified interface for MongoDB operations across different projects.

Usage:
    from shared.db import get_mongo_collection
    collection = get_mongo_collection("diligence_reports")
"""

from .mongo import get_mongo_collection

__version__ = "1.0.0"
__all__ = ["get_mongo_collection"]
