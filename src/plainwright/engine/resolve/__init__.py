"""Find what a sentence means on the live page.

snapshot/  capture the page and parse it into a tree
find/      match the wording and narrow to candidate elements
choose/    pick the one candidate, asking a model only when code cannot
resolver/  look at the page until a step has what it needs
"""

from plainwright.engine.resolve.resolver import Outcome, PageView, Resolver, Search

__all__ = ["Outcome", "PageView", "Resolver", "Search"]
