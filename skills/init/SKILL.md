---
name: init
description: "Create or improve the AGENTS.md of the current repository: analyze the codebase and write a concise agent guide with verified build, lint and test commands, the high-level architecture, project-specific conventions and non-obvious gotchas, merging in what CLAUDE.md, README.md, Cursor rules and Copilot instructions already say. Never creates a CLAUDE.md. Use when someone says 'init this repo', 'create an AGENTS.md', 'improve our AGENTS.md', 'migrate CLAUDE.md to AGENTS.md', 'set this project up for coding agents'. Not for the README (that is readme), API reference or changelog generation (documentation-generator), and not for auditing the code (code-analyzer)."
summary: "create or improve a repository's AGENTS.md — verified build, lint and test commands, high-level architecture, conventions and gotchas, merged from existing CLAUDE.md, README, Cursor and Copilot instructions"
category: documentation
compatibility: "Not tied to an application version; works on any repository."
risk: low
tags:
  - documentation
  - agents-md
  - onboarding
allowed-tools: Bash, Read, Grep, Glob, Edit, Write
argument-hint: "[extra instructions or focus areas]"
license: GPL-3.0-only
metadata:
  version: "1.1.0"
  author: "Tamás Jablonkai"
---

# init

Analyze this codebase and create or improve `AGENTS.md` in the repository root.
Never create `CLAUDE.md`.

User's extra instructions, if any: $ARGUMENTS

## Sources

- If `AGENTS.md` exists, improve it in place; do not rewrite it blindly. Keep hand-written
  rules you cannot disprove, and don't edit generated blocks.
- If `CLAUDE.md` exists, merge its relevant content into `AGENTS.md`, then ask before
  deleting `CLAUDE.md`. This also applies when it only points to `AGENTS.md` (symlink or
  `@AGENTS.md`): there is nothing to merge, but it should still go.
- Incorporate relevant parts of README.md, `.cursor/rules/`, `.cursorrules`
  and `.github/copilot-instructions.md`, without changing those files.
- Where docs disagree with the code or build files, the code wins.

## Content

- Build, lint and test commands, including how to run a single test
- High-level architecture that requires reading multiple files to understand
- Project-specific conventions and non-obvious gotchas

Keep it concise: agents load this file for every task. Omit generic advice and anything
easily discoverable.

Write `AGENTS.md` in English unless the user explicitly asks for another language. A
conversation, code comments or other docs in another language don't count as asking.
Translate what you merge in, and an existing non-English `AGENTS.md` too, so the file
doesn't end up in mixed languages. Keep commands, identifiers, quoted UI strings and
generated blocks as they are.

## Commands

Verify commands against the actual build files and CI config; do not invent any. Run the
safe ones (lint, tests) if the toolchain is already installed. Never run anything that
deploys, publishes, migrates or changes remote state.

## Report

Summarize what you corrected or dropped, where docs and code disagree, and which commands
you did not run. Don't commit unless asked.
