# Files

Attach files with the paper clip, or drop them on the message box. For files that several chats need, use a [project](projects-and-skills.md).

| File | What the model gets |
|---|---|
| Pictures | The picture, if the model can look at pictures |
| Text, code, CSV | The text |
| PDF | The text. Scanned pages are read by another model: see below |
| Word (`.docx`), Excel (`.xlsx`) | Text and tables |
| `.doc`, `.xls`, `.ppt`, `.pptx`, `.odt`, `.ods`, `.parquet` | Nothing: they are refused. Save them as PDF, `.docx`, `.xlsx` or `.csv` |

## Long Files

A file of up to 20,000 characters, about ten pages, is given to the model whole. Of a longer one it gets the start, and the parts that best match your question and the one before it. Below the answer you see which pages these were.

- **This works well** for a question about something particular, best with words that are in the file.
- **It does not work** for "summarise all of it" or "how often does it say…". For these, the model would need the whole file.

The files of a project are treated the same if they are too long together.

## Scanned Pages

Pages without text are read by a model that turns pictures into text. The start script does not download it. To get it (2.7 GB):

```bash
ollama pull glm-ocr
```

- **Without it**, Asthra says that the scanned pages could not be read. If the PDF has next to no other text, a model that can look at pictures gets the pages as pictures.
- **Time**: about a second for each page on a good graphics card, and about two minutes on an older computer without one.
- **Quality**: it read all of our English test pages without a mistake: a table, a form, two columns and a photo of a notice. For Malayalam it wrote words that look right but are not on the page. Do not rely on it for a language that its [publisher](https://huggingface.co/zai-org/GLM-OCR) does not list.

## Limits

| | |
|---|---|
| Size of a file | 100 MB |
| Text of a file | The first 2,000,000 characters |
| Scanned pages | The first 6 |
| PDF pages, spreadsheet cells | 500 pages, 1,000,000 cells |
| Time to read a file | 30 seconds |
| Word and Excel files, unpacked | 200 MB |

Asthra says when something was left out. You can change the first three: see [Configuration](../reference/configuration.md).

> [!NOTE]
> Files can contain hidden instructions for a model. Asthra tells the model to treat them as reference material only, but no model follows that perfectly. Be careful with files from people you do not know.
