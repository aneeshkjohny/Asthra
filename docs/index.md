# Asthra

Asthra is a private workbench for AI models that run on your own computer. You can chat with them about your files, and test them side by side: on code, pictures, video, objects and speech.

![A chat about a handbook of 14 pages. The answer lists the rules for batteries, and says which pages were read.](images/chat.webp)

## Start Here

| You want to | Read |
|---|---|
| Install Asthra and get a first answer | [Getting Started](user-guide/getting-started.md) |
| Learn what the app can do | [Chat](user-guide/chat.md), [Files](user-guide/files.md), [Projects and Skills](user-guide/projects-and-skills.md), [Playground](user-guide/playground.md) |
| Find a model that fits your computer | [Models](user-guide/models.md) |
| Know where your data is, and back it up | [Your Data](user-guide/your-data.md) |
| Fix a problem | [Troubleshooting](user-guide/troubleshooting.md) |
| Understand how it is built | [Architecture](architecture.md) |
| Change the code | [Developer Guide](developer-guide.md) |
| Look up a setting or an address of the API | [Configuration](reference/configuration.md), [API](reference/api.md), [The Stream of a Reply](reply-stream.md) |

## What Asthra Is, and Is Not

- **For one person, on one computer.** The server answers only the computer it runs on. There are no accounts and no passwords.
- **No cloud.** Models run in [Ollama](https://ollama.com) or in Asthra itself. Nothing you write is sent anywhere, unless you choose a model server on another computer or allow cloud models.
- **Models make mistakes.** Asthra shows what a model answers. It does not check whether that is true.
