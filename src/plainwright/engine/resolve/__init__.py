"""Find the one element on the live page that an instruction means.

snapshot/  capture the page and parse it into a tree
find/      match the wording and narrow to candidate elements
choose/    pick the one candidate, asking a model only when code cannot
"""
