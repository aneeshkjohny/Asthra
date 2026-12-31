# API

The page uses this API, and your own scripts can too, on the same computer. Requests and answers are JSON unless stated otherwise. There is no key. Browsers can only use it from the page of Asthra itself.

> [!NOTE]
> Until version 1.0.0, the API can change with any version.

## An Example

```bash
API=http://localhost:8787/api

CHAT=$(curl -s $API/conversations -H 'Content-Type: application/json' \
  -d '{"model": "gemma4:12b", "title": "From a script"}' |
  python3 -c 'import json, sys; print(json.load(sys.stdin)["id"])')

curl -N $API/conversations/$CHAT/turns -H 'Content-Type: application/json' \
  -d '{"content": "Name three rivers in Europe."}'
```

The answer comes piece by piece, as described in [The Stream of a Reply](../reply-stream.md).

## Chats

| Request | What it does |
|---|---|
| `GET /api/conversations` | All chats |
| `POST /api/conversations` | A new chat: `{"model", "title", "settings", "skills", "project_id"}`. Only `model` is required |
| `GET` `PATCH` `DELETE /api/conversations/{id}` | One chat |
| `POST /api/conversations/{id}/turns` | Add a message and stream the reply |
| `POST /api/conversations/{id}/stop` | End the reply that is being written. What there is of it is saved |
| `POST /api/conversations/{id}/messages` | Add a message without asking for a reply |
| `DELETE /api/conversations/{id}/messages/{message_id}` | Remove a message and all after it |
| `GET /api/conversations/{id}/export?format=md` | Download a chat, as `md` or `html` |
| `GET /api/search?q=` | Search in all messages |

The body of `turns`:

| Field | Meaning |
|---|---|
| `content` | The message |
| `attachments` | What `POST /api/upload` answered, for each file |
| `model` | Another model than that of the chat |
| `think`, `tools` | `true` or `false` |
| `regenerate` | `true` answers the last message again |
| `replaces` | The ID of an earlier message, whose place this one takes |

A chat gets one reply at a time. Until it is finished, the answer is 409.

## Files

| Request | What it does |
|---|---|
| `POST /api/upload` | Upload a file, as `file` in a form |
| `POST /api/upload/sound` | Upload a sound for the Playground: WAV, one channel, 16,000 values a second, 16 bits, at most 30 minutes |
| `GET /api/uploads/{name}` | Get a file |

## Projects and Skills

| Request | What it does |
|---|---|
| `GET` `POST /api/projects` | All projects, or a new one |
| `GET` `PATCH` `DELETE /api/projects/{id}` | One project |
| `GET` `POST /api/projects/{id}/files` | Its files, or another one |
| `DELETE /api/projects/{id}/files/{file_id}` | Remove a file |
| `GET /api/projects/{id}/files/{file_id}/download` | Get a file |
| `GET` `POST /api/skills` | All skills, or a new one |
| `GET` `PUT` `DELETE /api/skills/{name}` | One skill |

## Playground

| Request | What it does |
|---|---|
| `POST /api/playground/runs` | Run a test and stream the result |
| `POST /api/playground/runs/{id}/results` | Give the same input to another model: `{"model"}` |
| `GET /api/playground/runs` | The latest 50 |
| `GET` `DELETE /api/playground/runs/{id}` | One run |
| `GET /api/playground/tests` | The tests that go on without a connection, and what each is doing |
| `POST /api/playground/tests/{id}/stop` | End one of them |
| `GET /api/playground/times` | How long the latest videos took |
| `POST /api/playground/instructions` | What a model would be told for a review: all of it, and the part that you can replace |

The body of `runs` has `task`, `model` and what the task needs:

| `task` | Input | Settings, all optional |
|---|---|---|
| `make` | `text`: the page to build | `temperature` |
| `review` | `text`: the code, and `file`: its name, if it has one | `temperature`, `review`: `{"kinds": ["bug", "security", "speed", "clarity"], "depth", "first_line", "last_line", "instructions"}`. `depth` is `serious`, `normal` or `thorough` |
| `picture` | `text`: the question, `picture`: the ID of an upload | `temperature` |
| `detect`, `outline`, `depth` | `pictures`: up to 20 IDs, no `text` | |
| `draw` | `text`: the description | `draw`: `{"shape", "count": 1 to 4, "steps", "seed"}`. `shape` is `square`, `landscape` or `portrait` |
| `film` | `text`: the description | `film`: `{"shape", "seconds": 1 to 5, "steps", "seed"}` |
| `transcribe` | `sound`: the ID of an upload, no `text` | `hear`: `{"language": "en"}` |

- A review answers with JSON: `{"comments": [{"line", "quote", "kind", "comment", "fix"}]}`. If the number of a line does not fit, go by `quote`: small models miscount.
- `draw` and `film` go on when the connection is closed.
- A complete result is saved. The last event, `done`, has the ID of its run.

## Models and Programs

| Request | What it does |
|---|---|
| `GET /api/models` | All models for chatting and ONNX models. `program` says what runs each |
| `DELETE /api/models?name=` | Remove a model of Ollama |
| `GET /api/models/suggested` | The models that Asthra suggests |
| `GET /api/models/find?q=` | Search Hugging Face, or see what a model there can do |
| `GET /api/models/device` | Memory and graphics cards of the computer that Ollama runs on. With `?this=true`, of the one that Asthra runs on |
| `GET` `POST /api/models/downloads` | Downloads and how far they are, or a new one: `{"name"}` |
| `DELETE /api/models/downloads/{id}` | Cancel a download |
| `POST /api/models/own?name=` | Add a model. The body is a GGUF file |
| `GET` `POST` `PUT` `DELETE /api/models/onnx` | ONNX models. All but `GET` need `?name=`. `POST` takes the file, `PUT` takes `{"does", "names"}`, where `does` is `detect`, `outline` or `depth` |
| `GET` `POST` `DELETE /api/models/pictures` | Models for pictures and video. `POST` and `DELETE` need `?name=hf.co/publisher/model:file` |
| `GET` `POST` `DELETE /api/models/speech` | The same for speech, with names such as `hf.co/publisher/model:int8` |
| `GET /api/programs` | Programs that do not come with Asthra, and whether this computer can use them |
| `POST` `DELETE /api/programs/{name}` | Download a program, or remove it |
| `GET` `PUT` `DELETE /api/model-server` | Which Ollama is used: `{"url"}` |
| `POST /api/model-server/test` | Try an address without saving it |

## Data and State

| Request | What it does |
|---|---|
| `GET /api/data` | Where everything is, and what the settings let leave this computer |
| `GET /api/export` | A zip of everything |
| `DELETE /api/data` | Delete everything: `{"confirm": "DELETE"}` |
| `GET /api/health` | Is the server up, and is Ollama recent enough? |
| `GET /api/ready` | Can it answer a chat now? 503 if not |
