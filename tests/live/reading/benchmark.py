"""Compare models on the same sentences, many times each. It asks real models, so it costs money.

    uv run python tests/live/reading/benchmark.py --runs 10 openai:gpt-6-luna another:model

Each answer is one of:

right      the action, names and value that are meant, or a refusal where one is meant
repaired   a name was cut short, and code puts the word back when the page has it (``WholeName``)
refused    the sentence is fine, but the model could not read it. The author is told at once
wrong      something else was read, and nobody is told. This is the number to keep at zero

Every sentence is made up. None is an example in the prompt.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import time
from collections import Counter

from plainwright.engine.parser import (
    ACT_PARSING,
    CONDITION_PARSING,
    EXTRACT_PARSING,
    Instruction,
    LlmInstructionParser,
)
from plainwright.engine.resolve.find.whole_name import WholeName
from plainwright.engine.resolve.snapshot import SnapshotParser
from plainwright.errors import InstructionError, ModelUnavailableError
from plainwright.llm import LlmSettings
from plainwright.usage import UsageLedger

# The sentence, then the action, target, value and scope it must be read as. None is a refusal.
ACTS = [
    ("choose Express as the Delivery method", ("select", "Delivery method", "Express")),
    ("choose {size} as the Shirt size", ("select", "Shirt size", "{size}")),
    ("answer Yes to the dropdown 'Is this a gift?'", ("select", "Is this a gift?", "Yes")),
    ("choose No for 'Add gift wrapping?'", ("select", "Add gift wrapping?", "No")),
    ("pick Leeds from the Store list", ("select", "Store", "Leeds")),
    ("enter {name} as the Recipient's full name", ("type", "Recipient's full name", "{name}")),
    ("enter 2 as the Quantity within Travel mug", ("type", "Quantity", "2", "Travel mug")),
    ("search for {place} in Address lookup", ("type", "Address lookup", "{place}")),
    ("put {code} in the Voucher code box", ("type", "Voucher code", "{code}")),
    ("pick the Collect in store radio button", ("check", "Collect in store")),
    (
        "tick 'I accept the terms' within 'Returns policy'",
        ("check", "I accept the terms", None, "Returns policy"),
    ),
    ("click 'Next: Delivery & Payment'", ("click", "Next: Delivery & Payment")),
    ("click Save & continue to payment", ("click", "Save & continue to payment")),
    ("open Your orders", ("click", "Your orders")),
    ("click All categories", ("click", "All categories")),
    ("go to My wishlist", ("click", "My wishlist")),
    ("click Our stores in the Footer", ("click", "Our stores", None, "Footer")),
    ("open the link containing {order}", ("click", "{order}")),
    ("remove the tick from Email me offers", ("uncheck", "Email me offers")),
    ("scroll until Customer reviews is in view", ("scroll_to", "Customer reviews")),
    ("open https://shop.test/basket", ("navigate", None, "https://shop.test/basket")),
    ("press Escape", ("press", None, "Escape")),
    ("click the 3rd Remove button", None),
    ("click the Remove button beside Travel mug", None),
    ("click Pay now unless the total is 0", None),
    ("tick every box", None),
]
CONDITIONS = [
    ("Your basket is displayed", ("visible", "Your basket")),
    ("Your order is on its way is displayed", ("visible", "Your order is on its way")),
    ("My recent searches is shown", ("visible", "My recent searches")),
    ("All items dispatched is displayed", ("visible", "All items dispatched")),
    ("Your refund total is 40", ("has_value", "Your refund total", "40")),
    (
        "the page says 'Order received. We will email you soon.'",
        ("visible", "Order received. We will email you soon."),
    ),
    ("the page shows Payment taken", ("visible", "Payment taken")),
    ("the screen reads 'Nothing to pay'", ("visible", "Nothing to pay")),
    (
        "the Delivery status is Out for delivery",
        ("has_value", "Delivery status", "Out for delivery"),
    ),
    (
        "Delivery slot within Your order is Monday",
        ("has_value", "Delivery slot", "Monday", "Your order"),
    ),
    ("the 'Next: Payment' button is enabled", ("enabled", "Next: Payment")),
    ("Place order cannot be used yet", ("disabled", "Place order")),
    ("a heading containing 'results found' is displayed", ("visible", "results found")),
    ("the spinner has gone", ("hidden", "spinner")),
    ("Loading is done", ("hidden", "Loading")),
    ("Saving has finished", ("hidden", "Saving")),
    ("Uploading is complete", ("hidden", "Uploading")),
    ("Your session has expired is not on the page", ("hidden", "Your session has expired")),
    ("Gift wrapping is ticked", ("checked", "Gift wrapping")),
    ("the Voucher code field is blank", ("empty", "Voucher code")),
    ("Order notes mentions fragile", ("contains", "Order notes", "fragile")),
    ("the Delivery status is not Cancelled", ("not_has_value", "Delivery status", "Cancelled")),
    ("there are 3 rows in Basket", None),
    ("the Total is more than 40", None),
]
EXTRACTS = [
    ("get the Order reference", ("read", "Order reference")),
    ("read Your points balance", ("read", "Your points balance")),
    ("what does the Total within Your basket say", ("read", "Total", None, "Your basket")),
    ("get all the prices", None),
]
SENTENCES = [
    *((ACT_PARSING, *item) for item in ACTS),
    *((CONDITION_PARSING, *item) for item in CONDITIONS),
    *((EXTRACT_PARSING, *item) for item in EXTRACTS),
]


def fold(text: str | None) -> str | None:
    """The text in one case, or None."""
    return text.casefold() if text is not None else None


def parts(best: Instruction) -> tuple[str | None, ...]:
    """What was read, in the shape of the tables above."""
    scope = " / ".join(item.text for item in best.scopes) or None
    return best.action, fold(best.target.text if best.target else None), best.value, fold(scope)


def judge(best: Instruction | None, meant: tuple | None) -> str:
    """Which of the four kinds of answer this is."""
    if best is None:
        return "right" if meant is None else "refused"
    if meant is None:
        return "wrong"
    verb, target, value, scope = (*meant, None, None)[:4]
    wanted = (verb, fold(target), value, fold(scope))
    if parts(best) == wanted:
        return "right"
    labels = [json.dumps(name) for name in (target, scope) if name]
    page = "\n".join(f"- button {label} [ref=e{n}]" for n, label in enumerate(labels))
    whole = WholeName(SnapshotParser().parse(page)).restore(best)
    return "repaired" if parts(whole) == wanted else "wrong"


async def measure(model: str, runs: int, at_once: int) -> None:
    """Ask one model everything, ``runs`` times, and print how it did."""
    ledger = UsageLedger()
    settings = LlmSettings.load().model_copy(update={"model": model})
    tasks = {id(task): task for task, _, _ in SENTENCES}
    parsers = {
        key: LlmInstructionParser.from_settings(settings, task=task, ledger=ledger)
        for key, task in tasks.items()
    }
    gate = asyncio.Semaphore(at_once)
    seconds: list[float] = []

    async def ask(task: object, sentence: str, meant: tuple | None) -> tuple[str, str, str]:
        """One reading: the sentence, the kind of answer, and what was read."""
        async with gate:
            started = time.monotonic()
            try:
                best = (await parsers[id(task)].parse(sentence)).best
            except InstructionError as error:
                best, shown = None, f"refused: {error.problems[0][:90]}"
            except ModelUnavailableError as error:
                return sentence, "no answer", str(error)[:120]
            else:
                shown = best.described
            seconds.append(time.monotonic() - started)
            return sentence, judge(best, meant), shown

    answers = await asyncio.gather(*(ask(*item) for item in SENTENCES for _ in range(runs)))
    totals = Counter(kind for _, kind, _ in answers)
    kinds = ("right", "repaired", "refused", "wrong", "no answer")
    print(f"\n{model}: {len(SENTENCES)} sentences, {runs} runs each")
    print("  " + ", ".join(f"{kind} {totals[kind]}" for kind in kinds))
    print(f"  median {sorted(seconds)[len(seconds) // 2]:.1f}s a sentence. {ledger.summary()}")
    misses = Counter(answer for answer in answers if answer[1] != "right")
    for (sentence, kind, shown), count in misses.most_common():
        print(f"  {count:>3}x {kind:<9} {sentence}  ->  {shown}")


async def main() -> None:
    """Measure each model named on the command line, one after another."""
    options = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    options.add_argument("models", nargs="+", help="as provider:name")
    options.add_argument("--runs", type=int, default=10)
    options.add_argument("--at-once", type=int, default=10)
    chosen = options.parse_args()
    for model in chosen.models:
        await measure(model, chosen.runs, chosen.at_once)


if __name__ == "__main__":
    asyncio.run(main())
