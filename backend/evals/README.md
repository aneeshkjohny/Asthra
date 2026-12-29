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

## Add a case

Never use real documents, chats or names. Describe the file in `cases.json` (`documents.py` makes it), ask one question, and list the words that a right answer must have in `all`, and those it must not have in `none`. If the answer has to be worked out, list what it follows from in `given`. Add a case for every wrong answer that a change should fix.
