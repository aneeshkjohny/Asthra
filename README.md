<p align="center">
  <img src="assets/logo.svg" alt="Asthra logo" width="72" height="72"/>
</p>

<h1 align="center">Asthra</h1>

<p align="center">
  <strong>A clean, minimal chat for fully local LLMs.</strong><br/>
  Every request runs on <em>your</em> machine via <a href="https://ollama.com">Ollama</a> — no cloud, no API keys, works offline.
</p>

<p align="center">
  <a href="#"><img src="https://img.shields.io/badge/local%20LLM-Ollama-7a1f35?style=flat-square" alt="Local LLM via Ollama"/></a>
  <a href="#"><img src="https://img.shields.io/badge/stack-React%20%2B%20FastAPI-4b5563?style=flat-square" alt="Stack: React and FastAPI"/></a>
  <a href="#"><img src="https://img.shields.io/badge/private-by%20default-111827?style=flat-square" alt="Private by default"/></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.11+-3776ab?logo=python&style=flat-square" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/Node-18+-339933?logo=node.js&style=flat-square" alt="Node 18+" />
  <img src="https://img.shields.io/badge/storage-SQLite-003b57?style=flat-square" alt="SQLite storage" />
</p>

<br/>

Chat with AI models about your files, and test them side by side: on code, pictures, video, objects and speech. Asthra is for one person on one computer. Nothing you write leaves it, unless you decide so.

![A chat about a handbook of 14 pages. The answer lists the rules for batteries, and says which pages were read.](docs/images/chat.webp)

## Start

You need Linux or macOS, Python 3.11 or newer, and Node.js 18 or newer.

```bash
git clone https://github.com/aneeshkjohny/Asthra.git
cd Asthra
./start.sh
```

The script sets up what Asthra needs in the project folder, and starts it. It asks before it installs Ollama or downloads a model. Then open **http://localhost:8787**. [Getting Started](docs/user-guide/getting-started.md) has the details.

## What It Does

**Chat**

- Ask about PDF, Word, Excel, code and pictures. Asthra says which pages of a long file the model has read.
- Open a page that the model wrote beside the chat, and use it there.
- Group chats in projects, with shared instructions, files and skills.
- Search all chats, and save them as Markdown or HTML.

**Playground**

- Give one input to two models and compare what they make of it.
- Generate or review code, make pictures and video, ask about a picture, find objects and their shapes, estimate depth, and transcribe speech.

![Two models got the same photo. Both found the car, the bicycle, the dog and the benches.](docs/images/detect-objects.webp)

**Models**

- Find models on Hugging Face, see whether they fit your computer, and download them in the app.
- Add a model of your own: GGUF for chatting, ONNX for objects and depth.

## Private by Design

- The server answers only the computer it runs on. There are no accounts, no API keys and no telemetry.
- Models run in Ollama or in Asthra itself. Cloud models are off.
- Asthra goes online only to find and download models and programs, when you ask for it.
- Your data is in one folder. You can [export, back up and delete it](docs/user-guide/your-data.md). It is not encrypted by Asthra.

## Documentation

| | |
|---|---|
| [User Guide](docs/user-guide/getting-started.md) | [Chat](docs/user-guide/chat.md), [Files](docs/user-guide/files.md), [Projects and Skills](docs/user-guide/projects-and-skills.md), [Playground](docs/user-guide/playground.md), [Models](docs/user-guide/models.md), [Your Data](docs/user-guide/your-data.md), [Troubleshooting](docs/user-guide/troubleshooting.md) |
| [Architecture](docs/architecture.md) | How the parts work together, and why |
| [Developer Guide](docs/developer-guide.md) | Run it from source, test it, change it |
| Reference | [Configuration](docs/reference/configuration.md), [API](docs/reference/api.md), [The Stream of a Reply](docs/reply-stream.md) |
| [Changelog](CHANGELOG.md) | What is new |

## Contributing

Bug reports and ideas are welcome: see [CONTRIBUTING.md](CONTRIBUTING.md). Please report security problems [privately](.github/SECURITY.md).

## Licence

Asthra has no licence yet ([#47](https://github.com/aneeshkjohny/Asthra/issues/47)). Until it has one, you may look at the code, but not reuse it. The packages it uses are listed in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md), and the [licences of the suggested models](docs/user-guide/models.md#licences) are in the user guide.
