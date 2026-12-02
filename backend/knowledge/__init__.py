"""Xfyun-backed knowledge ingestion and learning services."""

from .config import XfyunSettings
from .pipeline import KnowledgePipeline

__all__ = ["KnowledgePipeline", "XfyunSettings"]
