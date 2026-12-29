# Wait for something slow: `wait`

`wait` keeps looking until something is true. Use it for a report, an upload or anything else that takes a while.

```python
await ui.wait("Report is displayed", seconds=60)
```

It looks for 30 seconds unless you pass `seconds=`. It goes on as soon as the thing is true, so a long limit does
not make a passing test slower.

## Do you need it?

Usually not. `act`, `expect` and `extract` already look for 5 seconds. Use `wait` when that is too short.

## What you can say

| Until | Say |
| --- | --- |
| Something appears | `Report is displayed`, `Order confirmed is shown` |
| Something goes away | `Loading is gone`, `Loading has finished`, `the spinner disappears` |
| A value changes | `Status changes to Paid`, `Status is not Paid` |
| Something can be used | `the Save button is enabled` |

Everything that [`expect`](04-expect.md#what-you-can-say) can check, `wait` can wait for.

## Good to know

- **Wait for what comes next**, not only for a spinner to go. A spinner that has not appeared yet also counts as
  gone.
- **If it never becomes true, the test fails**, and says what the page showed instead.
- **A wait never heals**, for the same reason as a check.
- **To give every wait longer**, set `wait_seconds`. See [Running tests](09-running-tests.md#how-long-a-step-waits).
