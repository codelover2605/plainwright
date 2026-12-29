# Tests of plainwright itself

These check the library, for people who change it. To see how to **use** plainwright, go to the
[examples](../examples/README.md).

| Folder | What it checks |
| --- | --- |
| `parser/` | Reading a sentence |
| `resolve/` | Finding the element that is meant |
| `executors/` | Acting, checking and extracting |
| `page/` | Working with the page in a real browser |
| `cache/` | Saving and reusing what sentences mean |
| `project/` | The docs, settings and code conventions |
| `live/` | A real model and a real site. Skipped unless `PLAINWRIGHT_LIVE=1` |

`uv run pytest` runs all but the last, with no model key. [CONTRIBUTING.md](../CONTRIBUTING.md) says more.
