# ADR-0034: the assistant of a project works only with the actions of the harnesses

- Status: accepted
- Date: 2026-12-27

## Context
The owner wants to ask for things in words, in one sheet, without learning commands. When a model worked on a project with a shell and an editor, it wrote scripts of its own whenever a harness did not do something: the result
did not come from the harness and could not be repeated.

## Decision
1. **Claude Code of the computer answers**, started for each message (`claude -p`) with the account the person already has: the platform keeps no keys. The conversation is resumed by its session.
2. **It has no tools of its own**: `--restricted --tools "" --strict-mcp-config`, from an empty folder, without the instructions of any repository. All it can use are the actions of `modules/assistant/tools.py`, served by the
   platform (Model Context Protocol) and valid only for that project, while that message is answered, with a key of its own.
3. **The actions are the use cases of the screens**, so the same rules hold: the shape of the data, what another person changed, one calculation at a time, always the whole project.
4. **The person decides what it may do**: change data, calculate, ask outside services (off by default). An action turned off answers that it is off.
5. **Every value it writes says where it came from**, in the log of the project. What the harnesses cannot do is recorded there as pending, not worked around.
6. **Only on the computer of the person** (`EPC_ASSISTANT`, off in production): on a shared server it would run with the account of the server.

## Consequences
- What is written and what is read of the project goes to the model provider of the account signed in. The screen says that it uses Claude Code.
- A file is read as text; drawings and pictures are not.
