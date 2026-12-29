# Contributing

Bug reports and ideas are welcome as [issues](https://github.com/aneeshkjohny/Asthra/issues/new/choose). Please report a security problem [privately](.github/SECURITY.md) instead.

**Code:** the project has no licence yet ([#47](https://github.com/aneeshkjohny/Asthra/issues/47)). Until it has one, please ask in an issue before you write code for it.

## Setting Up

The README says how to [get started](README.md#-getting-started), how to run the app with [hot reload](README.md#development-mode-hot-reload), and which [checks](README.md#checks) there are. All of them also run for every pull request, and have to pass.

The tests need neither Ollama nor a model: they use a stand-in, and must never start or call a real server.

## Making a Change

1. Pick an issue, or open one first if the change is more than a small fix.
2. Write a test that fails without your change. Then make the change.
3. Change only what the issue needs. Leave reformatting and renaming for a pull request of their own.
4. Add a dependency only if there is no reasonable way without it. Say why in the pull request, and follow [Updating dependencies](README.md#updating-dependencies).
5. If people who use the app will notice the change, add a line under "Unreleased" in [CHANGELOG.md](CHANGELOG.md).
6. Did you change `backend/models.json`, how the prompt is put together, the context budget, or how files are read? Then the answers may have changed too: run the [evaluation](backend/evals/README.md) and put its result into the pull request.

Never put real documents, chats or personal data into the repository, not into a test either.

## Commits and Pull Requests

- One commit for each step that makes sense on its own, with passing tests.
- The first line says what the commit does, as an instruction: "Keep a separate draft for each chat". No prefix, no full stop. Below it, say why, if that is not obvious.
- `Closes #12` at the end of the commit message and in the pull request closes the issue. Use `Part of #12` if something is still left to do.
- Keep a pull request under about 2,000 changed lines. Split a larger change into several that build on each other.
- Pull requests are merged with **Rebase and merge** only, so every commit ends up on `development` as you wrote it.

## Making a Release

1. In a pull request: set the version in `backend/app/__init__.py`, the only place that has it, and rename "Unreleased" in `CHANGELOG.md` to that version with the date, such as `## 0.3.0 (2027-01-15)`.
2. Once it is merged, tag that commit on `development` and push the tag: `git tag v0.3.0 && git push origin v0.3.0`.
3. The [release workflow](.github/workflows/release.yml) builds the app, checks that the archive runs, and makes a **draft** with the archive, the lists of its components (CycloneDX) and SHA-256 checksums. Read it, then publish it on GitHub.

`./release.sh` does the same on your computer, without publishing anything.
