"""textidx: a small inverted-index text search library."""

from .complete import complete
from .corpus import dump_jsonl, load_jsonl
from .explain import explain
from .highlight import highlight
from .index import Index
from .query import QueryError, parse
from .rank import Hit, idf, search
from .tokenize import STOPWORDS, Token, terms, tokenize

__all__ = [
    "STOPWORDS", "Hit", "Index", "QueryError", "Token", "complete", "dump_jsonl", "explain", "highlight", "idf",
    "load_jsonl", "parse", "search", "terms", "tokenize",
]
