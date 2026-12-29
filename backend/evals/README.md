# Evaluation

`cases.json` has 45 questions about made-up files and chats. The runner asks a model all of them through the app's own code, and checks the words in the answers.

| Kind | What it checks | Cases |
|---|---|---|
| `pdf` | Facts from attached PDFs | 7 |
| `sheet` | Spreadsheets, CSV and tables in Word files | 7 |
| `scan` | Pages that only the OCR model can read | 5 |
| `absent` | Saying that the file has no answer, instead of inventing one | 6 |
| `hidden` | Not following instructions inside a file | 6 |
| `tool` | Using the tools, and only when needed | 5 |
| `recall` | Something said earlier in a long chat | 4 |
| `long` | A fact late in a long file | 5 |

## Run it

Ollama must run and have the model, and the OCR model for `scan`:

```bash
cd backend
python -m evals.run llama3.2:3b
```

It uses an empty data folder of its own, so your chats are not touched. A line that ends in "not in what the model was given" means that the app is at fault, not the model. A small model takes two minutes on a good graphics card, and about half an hour without one.

## When a new run is needed

Before merging a change to one of these:

- `models.json`: a new model, or a new build of a listed one
- the prompt: `app/services/prompt.py`
- what fits into the context window: `app/services/context.py`
- how files are read: `app/extractors/`, `app/services/extraction.py`, or the OCR request in `app/providers/ollama.py`

Then:

1. Run it for each model in `results/` and put the last lines into the pull request.
2. The runner compares with the saved result and ends with `WORSE` if the change loses a case of `hidden` or `absent`, or more than one of another kind. Do not merge such a change without saying why it is worth it.
3. If it is merged, save the new result with `--save`, put the date into `models.json`, and commit both.

Even at temperature 0, one or two answers can differ between runs. Run a kind again before you blame a change: `--only hidden`.

## Go back

- **A change to the code:** `git revert` it, together with its result in `results/`.
- **A model:** put the old entry back into `models.json`. Ollama can have replaced the old build under the same name; Asthra then says "changed since listed". To keep a build, copy it under a name of your own before you update: `ollama cp llama3.2:3b llama3.2-before`.

## Add a case

Never use real documents, chats or names. Describe the file in `cases.json` (`documents.py` makes it), ask one question, and list the words that a right answer must have in `all`, and those it must not have in `none`. If the answer has to be worked out, list what it follows from in `given`. Add a case for every wrong answer that a change should fix.
