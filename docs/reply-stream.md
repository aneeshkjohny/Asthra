# The Stream of a Reply

`POST /api/conversations/{id}/turns` answers with server-sent events (`text/event-stream`), and so do `POST /api/playground/runs` and `POST /api/playground/runs/{id}/results`. Each event is one `data:` line with a JSON object, followed by an empty line.

```
data: {"type": "status", "text": "Waiting for the model…", "protocol": 1}

: waiting

data: {"type": "delta", "text": "Hel"}

data: {"type": "delta", "text": "lo"}

data: {"type": "done", "reason": "stop", "stats": {"duration_s": 2.0, "eval_count": 3, …}}
```

| Type | Meaning | Other fields |
|---|---|---|
| `status` | What the server is doing before the reply starts | `text` |
| `warning` | Something the model will not get to read | `text` |
| `sources` | The model got only parts of these files, because they are long | `files`, each with `name`, `pages` (numbers, for a PDF), `parts` (how many it got) and `of` (how many there are) |
| `delta` | The next piece of the reply | `text` |
| `thinking` | The next piece of the model's reasoning | `text` |
| `objects` | Only in the playground: what a model found in one of the pictures | `picture` (its ID) and `items`, the most certain first, each with `name`, `score` (from 0 to 1, and at least 0.05) and `box`: left, top, width and height as shares of the picture as it is shown. For outlining objects, each also has `shape`: a PNG of the size of the box, as base64, in which only the object is not transparent. Models that say what each point of the picture is give each kind once, the largest first, with its `share` of the picture (from 0 to 1) instead of `score` |
| `depth` | Only in the playground: how far away everything in one of the pictures is | `picture` (its ID) and `map`: a grey PNG in the shape of the picture, as base64, in which the nearest point is white. If that is the wrong way round, the model gives high numbers for what is far, and its file does not say so |
| `heard` | Only in the playground: a sentence in a sound, as soon as it is known | `text`, and `from` and `to`: the seconds between which it is said |
| `started` | Only in the playground, for making pictures and video: the test goes on when the connection is closed | `test`, the ID for `POST /api/playground/tests/{id}/stop` |
| `made` | Only in the playground: a picture or video is complete. All of them come together, at the end | `file`, its ID: it is at `/api/uploads/{file}` |
| `tool` | A tool was used | `name`, `args`, `result` |
| `done` | The reply is complete, and saved | `reason`, and `stats` unless it was stopped, by you or for repeating itself. In the playground also `run`, the ID under which the result was saved. For finding and outlining objects and for depth, `stats` has only `duration_s` and `picture_s`, the time of the model for one picture. For making pictures and video it has `duration_s`, `steps`, and `cooling_s` if the graphics card had to cool down in between: how much of the time that took. For transcribing it has `duration_s`, `sound_s` (how long the sound is) and `language`, its code, unless nobody speaks |
| `error` | The reply failed. What there was of it is saved | `text`, `code`, and `status` if the model server gave one |

- The last event is always one `done` or one `error`. A stream that ends without either was interrupted.
- `reason` is `stop` (the model was finished), `length` (it ran out of tokens), `tool_limit` (it kept asking for tools), `repetition` (it kept writing the same, which is saved only once), `stopped` (by you), or another word from the model server.
- `code` is `runtime_unavailable` (no connection to the model server), `timeout` (it did not answer), `model_error` (it reported a problem), `too_long` (only in the playground: the input does not fit into what the model can read), `no_picture` (only in the playground: the picture was deleted), `no_sound` (only in the playground: the sound was deleted), `no_vision` (only in the playground: the model cannot look at pictures), `no_program` (only for making pictures: the program for it is not installed), `bad_picture` (only for finding and outlining objects and for depth: a picture cannot be read), `interrupted`, `not_saved` or `internal`.
- A line that starts with a colon is a comment. One is sent after every 15 seconds without an event, so that nothing in between takes the connection for dead.
- In the playground, only a complete result is saved: not one that ended with `error` or `stopped`, or without a word. Only for a sound, no words can be the right result.
- Closing the connection ends the reply, but not a test that began with `started`: that one is finished and saved. To end it and know when it has been saved, use `POST /api/conversations/{id}/stop`.

## Versions

The first event also has `protocol`. The number goes up when a client written for the old version would get something wrong: an event or field is renamed or removed, or its meaning changes. Ignore types and fields you do not know: new ones can appear without a new number.
