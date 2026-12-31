# Getting Started

## What You Need

| | |
|---|---|
| Computer | Linux or macOS. The start script needs a Unix shell, so on Windows it needs [WSL](https://learn.microsoft.com/windows/wsl/), which we have not tried yet |
| Memory | 8 GB for small models, 16 GB or more for better ones. A graphics card makes answers much faster, but is not required |
| Disk | About 2 GB for the smallest suggested model, 18 GB for the largest |
| Python | 3.11 or newer. On Debian and Ubuntu, also the package `python3-venv` |
| Node.js | 18 or newer, to build the page |
| Ollama | 0.35 or newer. The start script can install it for you |

## Install and Start

```bash
git clone https://github.com/aneeshkjohny/Asthra.git
cd Asthra
./start.sh
```

The first start takes a few minutes. The script:

1. installs the Python and Node packages, inside the project folder;
2. looks for **Ollama**, starts it if necessary, or offers to install it;
3. looks for a **model**, and offers a few to download if you have none;
4. builds the page and starts Asthra.

It asks before it installs software or downloads a model. Then open **<http://localhost:8787>**.

![The empty chat, with four suggestions, the message box below and the list of chats at the left.](../images/start.webp)

To stop Asthra, press <kbd>Ctrl</kbd>+<kbd>C</kbd> in the terminal. To start it again, run `./start.sh`: it skips what is already done.

## Your First Chat

1. Choose a model at the top right.
2. Write a message and press <kbd>Enter</kbd>.
3. The first answer takes longer, because the model has to be loaded.

## Which Model to Begin With

Asthra suggests three. All of them were asked the same 45 questions about files and chats, through the app itself.

| Model | Download | Right answers | Good for |
|---|---|---|---|
| `llama3.2:3b` | 2 GB | 38 of 45 | Computers without a graphics card |
| `gemma4:12b` | 8 GB | 42 of 45 | Most tasks, also with pictures |
| `qwen3.8` | 18 GB | 43 of 45 | The best answers, on a card with 24 GB |

[Models](models.md) says how to get others.

## Options of the Start Script

| Command | What it does |
|---|---|
| `./start.sh` | Sets up what is missing, then starts Asthra |
| `./start.sh --setup` | Only sets up |
| `./start.sh --yes` | Asks nothing and installs no software. Gets a small model if you have none |
| `./start.sh --dev` | For [working on the code](../developer-guide.md) |

## Update

```bash
git pull
./start.sh
```

If the database has to change, Asthra makes a copy of it first. [CHANGELOG.md](https://github.com/aneeshkjohny/Asthra/blob/development/CHANGELOG.md) marks what needs your attention.
