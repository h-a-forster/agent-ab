"""A small in-memory full-text search index."""

from .analysis import STOP_WORDS, normalize, tokenize
from .index import Index
from .query import Clause, parse_query

__all__ = ["Index", "STOP_WORDS", "normalize", "tokenize", "Clause", "parse_query"]
