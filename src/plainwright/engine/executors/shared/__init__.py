"""What every step has, whatever it does.

executor.py      Executor and StepResult: the shape of every executor. Start here
step_options.py  StepOptions: what an author may pass besides the sentence
placeholders.py  Placeholders: fills {name} from values=, and hides secrets
step_log.py      StepLog: one line of JSON per step
"""

from plainwright.engine.executors.shared.executor import Executor, StepResult
from plainwright.engine.executors.shared.placeholders import Placeholders
from plainwright.engine.executors.shared.step_log import StepLog
from plainwright.engine.executors.shared.step_options import StepOptions

__all__ = ["Executor", "Placeholders", "StepLog", "StepOptions", "StepResult"]
