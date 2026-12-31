# Chat

![A chat with an attached PDF. The answer names the pages that were read.](../images/chat.webp)

At the left are your projects and chats, at the top the chat's name, its settings and the model, and below the message box. The two symbols at the top, a speech bubble and a flask, change between the chat and the [Playground](playground.md).

## Write a Message

| Key | What it does |
|---|---|
| <kbd>Enter</kbd> | Send |
| <kbd>Shift</kbd>+<kbd>Enter</kbd> | New line |
| <kbd>/</kbd> | Choose a [skill](projects-and-skills.md#skills) for this message |
| <kbd>Ctrl</kbd> or <kbd>⌘</kbd>+<kbd>K</kbd> | New chat |
| <kbd>N</kbd> | New chat, while you are not writing |

Below the text are three buttons: **attach files** (or drop them on the message box), **skills**, and a light bulb for **thinking**. It appears if the model can think before it answers. Its thoughts are above the answer, under **Thought Process**. Some models think even when it is off.

What you have written stays in its chat, also when you open another one.

## Correct an Answer

- **Stop** ends an answer. What is there of it is kept.
- **Regenerate** asks for the last answer again, also from another model if you change it first.
- **Edit** changes your last question and answers it again.

A model that keeps repeating itself is stopped by Asthra.

## Pages and Drawings

If a model writes an HTML page or an SVG drawing, you can open it beside the chat and use it there. You can copy its code or save it as a file.

![A price calculator that a model wrote, open and in use beside the chat.](../images/artifact.webp)

The page is locked in: it cannot read your chats or load anything from the internet.

## Settings for One Chat

The sliders at the top right open the settings of this chat.

![The settings of a chat: instructions, creativity and the limit of a reply.](../images/chat-settings.webp)

- **Instructions**: what the model should always keep in mind.
- **Creativity**: low for facts and code, high for ideas (the temperature).
- **Reply Length Limit**: cuts off answers that get too long.

## Tools

A model that can use tools gets a **calculator** and a **clock**. The answer shows which it used, with the input and the result.

A third tool runs Python code. It is off, because that code can read and change your files. Turn it on only if you accept that: `ASTHRA_ENABLE_PYTHON_TOOL=1`.

## Find, Rename, Move, Save

- **Search Chats** finds words in all messages, also parts of words.
- The three dots beside a chat rename it, move it to a project, or delete it.
- The arrow at the top saves the chat as Markdown or HTML.

## When a Chat Gets Long

Every model can read only so much at once. If a chat becomes longer, the oldest messages are left out, and Asthra says so above the answer. Start a new chat for a new subject. [ASTHRA_CONTEXT_WINDOW](../reference/configuration.md) gives models more room, which needs more memory.

## Theme and Colour

**Settings → Appearance** has a light and a dark theme, six colours, and one of your own.

![The dark theme, with the settings for theme and colour.](../images/appearance.webp)
