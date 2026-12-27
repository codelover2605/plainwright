"""The engine behind the steps. A step goes through these packages in this order.

executors/   Act, Wait, Assert and Extract: one step from sentence to result
parser/      read the sentence into an Instruction
resolve/     find what it means on the live page
page/        act on live elements and read from them

cache/       keeps what the parser and resolve/ worked out, for the next run
"""
