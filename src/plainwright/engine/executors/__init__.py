"""The steps an author can write. Every executor lives here.

executor.py      Executor and StepResult: the shape of every executor
act.py           Act: do something to an element or the page
wait.py          Wait: wait until something is true
assertion.py     Assert: fail unless something is true (assert is a Python keyword)
extract.py       Extract: return what an element shows
conditions/      what Wait and Assert share
step_options.py  StepOptions: what an author may pass besides the sentence
placeholders.py  Placeholders: fills {name} from values=, and hides secrets
step_log.py      StepLog: one line of JSON per step
"""
