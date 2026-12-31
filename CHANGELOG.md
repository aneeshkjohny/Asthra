# Changelog

What changed for the people who use Asthra, the newest version first. Versions follow [Semantic Versioning](https://semver.org): until 1.0.0, a new middle number can bring changes that need your attention, and these are marked **Attention**.

## Unreleased

### Added

- Files longer than a model can read at once: the model gets their start and the parts that match the question, and the reply says which parts these were.
- **Settings → Models**: find models on Hugging Face, see what they can do, how they scored and whether they fit your computer, and download them; add a model of your own from a GGUF file, and remove models. ONNX models that find objects in pictures can be added too. Models can also be on another computer.
- **Settings → Models** also finds models that make pictures and video on Hugging Face (Z-Image, FLUX.2 Klein 4B, Stable Diffusion 1.5 and XL, Wan 2.1 1.3B, from any publisher), and downloads them with the other files that they need, and the program stable-diffusion.cpp that runs them. It finds models for speech too: Whisper, in ONNX files from any publisher.
- Editing the last question and answering it again; a separate draft for each chat; renaming chats.
- **Settings → Data**: export everything, delete everything. Chats can also be removed after a number of days (`ASTHRA_RETENTION_DAYS`).
- `backend/backup.py` to back up and restore, and `backend/cleanup.py` to find files that no chat or test refers to.
- Warnings when the model does not get all of a file or chat, when Ollama is not running, and when it is too old.
- **Settings → Appearance**: light or dark, and the colour of buttons and icons: one of six, or your own.
- **Playground**, next to the chat: test a model with one input, outside of any chat. **Generate Code**: describe a page, watch the model write it, and use it right there. **Review Code**: paste code or open a file, and the comments of the model are shown right there, below the lines they are about, with the old and the new line of a suggested fix. If a model miscounts, its comment is moved to the line that it quotes. You choose what it looks for, how deep it goes and which lines it is about, and you can read and change its instructions. **Generate Pictures**: describe a picture, and choose its shape, how many you want, the steps and the seed. It is finished even if you close the page, and the clock shows what is still running. **Generate Video**: describe a scene, and choose its shape and its length of up to 5 seconds. It says beforehand about how long that takes, going by your earlier videos, and shows some frames below the video to jump to. If an NVIDIA card gets too hot on Linux, making pictures and video pauses until it is cooler (`ASTHRA_MAX_GPU_TEMPERATURE`). **Ask About a Picture**: the answer is shown beside the picture. **Detect Objects**: see on your pictures what a YOLO or DETR model of your own finds, and how certain it is; a slider and the kinds of objects change what is shown at once. **Outline Objects**: the same with the shape of each object, or with what each part of the picture is. **Estimate Depth**: what is near and what is far, over the picture, with a line between them that you can move. **Transcribe Speech**: open a sound file or record yourself, and the model writes down what is said, with the times. Click a sentence to hear it. With two models, the words that they heard differently are marked. Two models can get the same input, one after the other, to compare them. Each model of Ollama has the graphics card to itself. Tests are saved and can be opened again, with the clock beside the flask.
- Settings for one chat have a place of their own, at the top of the chat. **Settings** is for the whole app.
- A user guide with pictures, a description of the architecture and a guide for developers, in `docs/`.
- Use with the keyboard alone, names for screen readers, and better contrast.

### Changed

- **Settings → Models** also shows how `gemma4:12b` and `qwen3.8` did in the evaluation of Asthra: 42 and 43 of 45.
- Messages use the whole width of the window, and **Settings** two thirds of it.
- **Attention:** needs Python 3.11 or newer. `start.sh` installs into `.venv` in the project folder, and asks before it installs software or downloads a model.
- **Attention:** the server only answers this computer. The option to open it to a network is gone.
- **Attention:** the tool that runs Python code is off unless `ASTHRA_ENABLE_PYTHON_TOOL=1` is set, and cloud models are hidden unless they are allowed.
- **Attention:** the database is upgraded when the app starts, after a copy of it was made (`asthra.db.bak-…` in the data folder). To go back to an older version of the app, put that copy back.
- **Attention:** another model reads scanned pages: `glm-ocr`. It keeps the columns of tables. Get it with `ollama pull glm-ocr`; the one before it is no longer used unless `ASTHRA_OCR_MODEL` names it.
- A new look, with icons in place of emojis and with buttons, menus and headings in title case. The list of models says what each of them can do.
- A reply goes on when the page is closed, and is saved by the server.
- Pages that a model writes open only when asked, without access to the network.
- Search finds words in any order, and parts of words.
- The pages about the API (`/docs` and `/redoc`) are gone. They loaded scripts from the internet.
- `.doc`, `.xls`, `.ppt`, `.pptx`, `.odt`, `.ods` and `.parquet` files are refused, because they were never read properly.

### Fixed

- Scanned PDFs no longer stop a chat, and the scanned pages of a mixed PDF are read.
- The **Copy** button of a code block copies the code. For highlighted code it copied `[object Object]`.
- Line breaks in messages, headers in Word files, and numbers in scanned pages are kept.
- A model that repeats itself without end is stopped, and the repeated text is kept only once. Models that only read scanned pages are marked as such and no longer chosen for a chat by themselves.
- Saving the settings of a chat no longer limits its replies to 2048 tokens unasked. A chat remembers whether the model thinks first.
- Stopping a reply keeps what was written, and answering again does not repeat the chat.
- Deleting a chat deletes its files.
