# Your Data

## What Stays, and What Leaves

Your chats, test runs and files stay on your computer, in one database and one folder. There is no account and no telemetry.

| When | What goes where |
|---|---|
| You look for a model | Your search words go to Hugging Face, or the name to the Ollama library |
| You download a model or program | Hugging Face, the Ollama library or GitHub learn which one, and your internet address |
| You install or update Asthra | `pip` and `npm` download packages |
| You set a model server on another computer | Chats, tests and files go there. This is encrypted only if the address begins with `https`, or your network encrypts it |
| You allow cloud models (`ASTHRA_ALLOW_CLOUD_MODELS=1`) | What you send to such a model goes to ollama.com |

**Settings → Data** says where everything is, and what your settings let leave this computer.

![The data settings: where chats and files are, export, and deleting everything.](../images/data.webp)

> [!IMPORTANT]
> On Linux and macOS, only your account can open the data folder, but Asthra does not encrypt it. Turn on the disk encryption of your computer to protect it if the computer is lost.

## Save Everything

**Export Everything** in **Settings → Data** downloads a zip with all chats (to read, and as JSON), test runs, projects and attached files.

## Back Up and Restore

The export is for reading. To be able to go back, make a backup:

```bash
python3 backend/backup.py backup  ~/asthra-backup    # also while Asthra is running
python3 backend/backup.py restore ~/asthra-backup    # stop Asthra first
```

- A backup has the database, the files and the skills, with a checksum of each. It contains your chats: keep it as carefully as the originals, outside the project folder.
- Restoring checks every file first. It deletes nothing: what it replaces is moved to `backend/replaced-<date>`.
- Models are not in it.

**To move to another computer**, install Asthra there, copy the backup over, and restore it before you begin to chat. Then get your models again. Copy `backend/models/` too, if you added ONNX models or downloaded some for pictures, video or speech.

## Delete

- **One chat or test**: the three dots beside it, or the bin in the list of earlier runs.
- **Everything**: **Settings → Data**, and type `DELETE`. This also removes the copies from upgrades and restores. Models, skills, the address of the model server, and backups in other places stay.
- **After some time**: with `ASTHRA_RETENTION_DAYS=90`, chats and tests that were not used for 90 days are removed when Asthra starts. Backups still have them.
- **Files that nothing refers to**, such as those that you attached but never sent: `python3 backend/cleanup.py` lists them, and `--delete` removes them.
