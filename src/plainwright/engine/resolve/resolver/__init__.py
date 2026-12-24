"""Look at the live page until a step has what it needs.

resolver.py        Resolver: capture and look until done
search.py          Search: the interface of a look
page_view.py       PageView: narrow and choose within one snapshot
outcome.py         Outcome: what one look found
element_search.py  ElementSearch: the look for a single element
"""

from plainwright.engine.resolve.resolver.outcome import Outcome
from plainwright.engine.resolve.resolver.page_view import PageView
from plainwright.engine.resolve.resolver.resolver import Resolver
from plainwright.engine.resolve.resolver.search import Search

__all__ = ["Outcome", "PageView", "Resolver", "Search"]
