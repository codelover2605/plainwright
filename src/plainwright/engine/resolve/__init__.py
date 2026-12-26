"""Find what a sentence means on the live page.

resolver.py        Resolver: capture the page and look, until a step has what it needs. Start here
search.py          Search: the interface of a look
element_search.py  ElementSearch: the look for a single element
page_view.py       PageView: find candidates and choose one, within one snapshot
outcome.py         Outcome: what one look found
snapshot/          capture the page and parse it into a tree
find/              find the elements that the wording could mean
choose/            pick the one that is meant, asking a model only when code cannot
"""

from plainwright.engine.resolve.outcome import Outcome
from plainwright.engine.resolve.page_view import PageView
from plainwright.engine.resolve.resolver import Resolver
from plainwright.engine.resolve.search import Search

__all__ = ["Outcome", "PageView", "Resolver", "Search"]
