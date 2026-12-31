# Projects and Skills

## Projects

A project groups chats that belong together, and gives all of them the same instructions, skills and files.

![A project with its name, instructions, default skills and shared documents.](../images/project.webp)

1. Select the plus beside **Projects** at the left.
2. Give it a name. **Instructions** count for every chat in it, in addition to those of the chat.
3. Select the skills that all its chats should use.
4. Save the project, then open it again to add **Shared Documents**. The model can use them in each of its chats. Pictures are not used here.

To move a chat into a project, use the three dots beside it. If you delete a project, its chats are kept.

## Skills

A skill is a set of instructions that you use again and again, such as "review this code" or "summarise this in six lines".

![The list of skills in the settings: code review, explain and summarise.](../images/skills.webp)

There are three ways to use one:

- **For one message:** write `/` and choose it, such as `/summarize`.
- **For a chat:** pin it with the lightning symbol below the message box.
- **For a project:** select it under **Default Skills**.

**Settings → Skills** adds, changes and removes skills. Each is a Markdown file in the folder `skills/`, so you can also write it with an editor:

```markdown
---
description: Answer like a patient teacher
---

Explain it step by step, with one small example for each step.
End with a question that checks whether I understood.
```

Save it as `skills/teacher.md`, and use it as `/teacher`.
