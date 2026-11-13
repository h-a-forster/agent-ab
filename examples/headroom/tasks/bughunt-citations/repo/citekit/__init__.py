"""citekit: author-date bibliographies and in-text citations."""

from .authors import intext_authors, reference_authors
from .bibliography import Bibliography, Entry
from .errors import CitationError
from .folding import fold, title_key
from .names import Name, initials, intext_name, parse_name, reference_name
from .pages import format_pages, page_count

__all__ = [
    "Bibliography", "CitationError", "Entry", "Name", "fold", "format_pages", "initials",
    "intext_authors", "intext_name", "page_count", "parse_name", "reference_authors",
    "reference_name", "title_key",
]
