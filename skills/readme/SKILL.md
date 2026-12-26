---
name: readme
description: "Create or improve the README.md of a repository or package: work out from the code what the project does and who it is for, then write a README a newcomer can follow, with install steps and usage examples that were actually run, correcting whatever no longer matches the code and keeping hand-written prose. Use it for the whole file or a single section. Use when someone says 'write a README', 'our README is out of date', 'improve the README', 'this README is too long', 'check that the README examples still run', 'add a getting started section to the README', 'document how to run this project'. Not for agent instructions (that is init, for AGENTS.md), and not for API reference, doc comments or changelogs (documentation-generator)."
summary: "create or improve a repository's README.md — what the project is, install steps and usage examples that were run, stale facts corrected against the code, hand-written prose, translations and inbound links kept intact"
category: documentation
compatibility: "Not tied to an application version; works on any repository."
risk: low
tags:
  - documentation
  - readme
  - onboarding
allowed-tools: Bash, Read, Grep, Glob, Edit, Write
argument-hint: "[path to the package, extra instructions or focus areas]"
license: GPL-3.0-only
metadata:
  version: "1.1.0"
  author: "Tamás Jablonkai"
---

# readme

Create or improve `README.md` in the repository root, or in the package the user names.

User's extra instructions, if any: $ARGUMENTS

The reader is a person who has just found the project and wants to know what it is, whether
it fits, and how to get it working. Whatever serves only contributors or coding agents
belongs in `CONTRIBUTING.md` or `AGENTS.md`; link to those files if they exist.

## Existing README

- Improve it in place. Keep its voice and the prose only a human could have written:
  motivation, comparisons, warnings, credits.
- Don't edit generated blocks by hand. Find the generator and run it if it only writes
  local files.
- Before renaming or removing a heading, search the repository for links to its anchor
  (`README.md#...`), including strings in source code. Keep the anchors that are in use.
- When shortening, move details to the existing docs, or confirm they are already there.
  Don't let a fact disappear.
- If there are translations (`README.hu.md` and the like), make the same factual
  corrections in them.

## Content

Pick what the project needs, in the order a newcomer needs it:

1. Name and one or two sentences: what it does and for whom
2. Install, with requirements
3. Quick start: the smallest example that does something useful, with its real output
4. Usage and configuration: the common tasks; link to longer reference docs
5. Links to contributing and other docs, and the license

Write a new README in English unless the user explicitly asks for another language. A
conversation, code comments or other docs in another language don't count as asking. An
existing README keeps its language unless the user asks to change it.

Leave out sections with nothing to say, and don't list what the file tree already shows.

## Facts

- Take versions, flags, defaults and environment variables from the code and build files.
  Where the README disagrees with them, the code wins.
- Run the install and usage examples if the toolchain is already installed, and paste the
  real output. Work on a temporary copy when they would leave files behind. Before trying
  a server, check that its port is free, so requests don't reach someone else's process.
  Never run anything that deploys, publishes or changes remote state.
- Give a registry install command (`npm install x`, `pip install x`, `brew install x`) only
  if the package really is published there. A registry link or badge in the project proves
  nothing: look the name up, unless the package is marked private. Otherwise document
  installing from source, and if you could not check, say so in the report.
- Don't invent badges, screenshots, a license, a roadmap, benchmarks or a motivation. If
  something important is missing, such as a license, say so in the report instead of
  putting a placeholder in the README.
- Check that every relative link and image resolves.

## Report

Summarize what you corrected, moved or dropped, which claims you could not verify, and
which examples you did not run. Don't commit unless asked.
