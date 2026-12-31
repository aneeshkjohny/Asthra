# Troubleshooting

## Starting

**"Can't reach Ollama"**
Ollama is not running. Start it with `ollama serve`, or run `./start.sh` again. If your models are on another computer, check the address in **Settings → Models**, under **Model Server**.

**Asthra says that my Ollama is too old**
Older versions have known security flaws. Get the current one from [ollama.com](https://ollama.com/download).

**Port 8787 is in use**
Choose another one: `ASTHRA_PORT=8790 ./start.sh`.

**I cannot open Asthra from another computer**
That is on purpose: it has no passwords. Use an SSH tunnel: run `ssh -L 8787:127.0.0.1:8787 you@that-computer` on the computer in front of you, then open <http://localhost:8787> there.

## Answers

**The first answer takes very long**
The model is being loaded. Later answers begin sooner. If every answer is slow, the model probably does not fit into the memory of the graphics card: try a smaller one. After a test in the Playground, the next answer takes longer too, because the test had the card to itself.

**"Waiting for another reply or test to finish…"**
Asthra writes one reply at a time. `ASTHRA_MAX_GENERATIONS` allows more, if you have the memory.

**The model did not read all of my file**
See [Long Files](files.md#long-files).

**The model does not see my picture**
It cannot look at pictures. The list of models says which can.

## Pictures, Video and Speech

**The program for pictures cannot run on this computer**
See [For Pictures and Video](models.md#for-pictures-and-video) for what it needs, and how to build it yourself.

**Making a video stops now and then**
The graphics card is hot, and Asthra lets it cool down. It goes on by itself.

**The microphone does not work**
The browser asks for permission once. Allow it in the settings for this site, beside the address.

## Data

**`database disk image is malformed`**
The database is damaged. Stop Asthra and [restore your latest backup](your-data.md#back-up-and-restore).

**An update failed, or I want to go back**
Before it changes the database, Asthra copies it to `backend/asthra.db.bak-vN`. Stop Asthra, move `asthra.db`, `asthra.db-wal` and `asthra.db-shm` out of `backend/`, copy `asthra.db.bak-vN` to `asthra.db`, and start the version that you had before.

**The disk is full**
Free some space and start Asthra again. A change that was being saved is undone as a whole, so the last message may be missing.

**A download was interrupted**
Start it again. It goes on from where it was.

## Nothing Here Helps

[Open an issue](https://github.com/aneeshkjohny/Asthra/issues/new/choose), with what you did, what happened, and the last lines in the terminal. The log never has the text of your chats or the names of your files. Report a security problem [privately](https://github.com/aneeshkjohny/Asthra/blob/development/.github/SECURITY.md).
