"""What every step has, whatever it does.

executor.py          Executor and StepResult: the shape of every executor. Start here
step_options.py      StepOptions: what an author may pass besides the sentence
placeholders.py      Placeholders: fills {name} from values=, and hides secrets
step_log.py          StepLog: one line of JSON per step
failure_recorder.py  FailureRecorder: a screenshot and a trace for each step that fails
trace_cleaner.py     TraceCleaner: takes secrets out of a trace
"""

from plainwright.engine.executors.shared.executor import Executor, StepResult
from plainwright.engine.executors.shared.failure_recorder import FailureRecorder
from plainwright.engine.executors.shared.placeholders import Placeholders
from plainwright.engine.executors.shared.step_log import StepLog
from plainwright.engine.executors.shared.step_options import StepOptions
from plainwright.engine.executors.shared.trace_cleaner import TraceCleaner

__all__ = [
    "Executor",
    "FailureRecorder",
    "Placeholders",
    "StepLog",
    "StepOptions",
    "StepResult",
    "TraceCleaner",
]
