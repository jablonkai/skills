---
name: update-dependencies
description: "Update a project's dependencies to their latest stable versions, major releases included: look versions up in the registries, skip pre-releases, respect the supported runtime and deliberate pins, migrate the code across breaking changes, and prove it with the project's own build and tests. Covers npm/pnpm/yarn/bun, uv/Poetry/pip, Gradle version catalogs and the wrapper, Cargo, Dart/Flutter, SwiftPM/CocoaPods, Go, Bundler, NuGet and Composer. Use when someone says 'update the dependencies', 'bump everything to latest', 'upgrade our packages', 'what is outdated?', 'our libs are ancient', 'update libs.versions.toml', 'upgrade React to the newest major', or wants Dependabot/Renovate bumps done by hand. Not for a build that broke on CI without an upgrade request (github-fix-ci-error), a general audit (code-analyzer), or updating the skills, apps or system packages installed on the machine."
summary: "update a project's dependencies to the latest stable versions — registry lookups without pre-releases, runtime limits and deliberate pins respected, majors migrated one at a time, proven by the project's own build and tests"
category: code-quality
compatibility: "Not tied to an application version; uses the project's own package manager. The bundled lookup script needs Python 3.9+ and network access."
risk: medium
tags:
  - dependencies
  - upgrade
  - migration
  - maintenance
allowed-tools: Bash, Read, Grep, Glob, Edit, Write, WebFetch, WebSearch
argument-hint: "[packages, path or scope, e.g. 'minor only', 'just report']"
license: GPL-3.0-only
metadata:
  version: "1.0.0"
  author: "Tamás Jablonkai"
---

# update-dependencies

Bring the project's direct dependencies to the newest stable release that works, and leave
the project as healthy as it was before.

User's scope or extra instructions, if any: $ARGUMENTS

Without a narrower request, the scope is every direct runtime, dev and build dependency,
including build plugins and the build tool's wrapper, major versions included. A question
("what is outdated, what would break?") gets a report and no changed file: do steps 1–3,
read the changelogs, and try the upgrade in a temporary copy of the project. Language runtimes,
minimum OS or SDK levels, CI actions and container images are not dependencies: mention
outdated ones, but change them only when asked.

## 1. Baseline

- Check `git status`. If manifests or lockfiles have uncommitted changes, ask before
  mixing yours in.
- Find every manifest (workspaces, modules, examples) and tell the package manager from the
  lockfile. Use that one only; a second lockfile is a defect.
- Run the project's build, tests, linter and type checker **before** changing anything, and
  note failures and warnings. Otherwise you can't tell what the update broke. A test that
  already fails stays as it is and goes in the report.

## 2. Limits

Find out what holds versions back before looking for newer ones:

- **Supported runtime**: `engines`, `.nvmrc`, `requires-python`, `rust-version`, `sdk:`,
  `minSdk`, `jvmTarget`, the CI matrix. The newest usable version is the newest one that
  supports the *lowest* runtime the project promises. The runtime on this machine is often
  newer, so an install that succeeds here proves nothing. Raising the floor drops users, so
  it is the user's decision: stay on the last compatible release and say what a higher
  floor would unlock. This covers development tools too when CI runs them on that runtime.
- **Deliberate pins**: comments beside the version, `renovate.json`, `dependabot.yml`,
  `overrides`/`resolutions`, constraints files, docs, `git log -S'<package>'`. If the reason
  given still holds, keep the pin. The thing it protects may live outside this repository, so
  not finding it here doesn't make the pin obsolete. If it does look obsolete, say why in
  the report and leave the decision to the user. An exact version without any reason is
  just a style: update it and keep it exact.
- **Release-age rules** (`minimumReleaseAge`, `min-release-age`, `exclude-newer`): these
  guard against hijacked releases; don't bypass them.

## 3. Find the versions

Look every version up; the ones you remember are out of date. The package manager's own
"outdated" command knows private registries and resolver constraints. The bundled script
covers what those miss (Gradle, plugins, git tags) and shows runtime requirements:

```bash
python3 <skill-dir>/scripts/latest_stable.py --floor node=20 --floor python=3.11 \
  npm:chalk@4.1.2 pypi:numpy@1.26.0 maven:com.squareup.okio:okio@3.9.0 \
  plugin:org.jetbrains.kotlin.jvm@2.1.0 gradle:gradle@8.10
```

It leaves out pre-releases, yanked and deprecated releases; `--help` lists all ecosystems.
`MAJOR` in its output marks a likely breaking step (for 0.x, a new minor), `needs` is what the
newest release requires, and `fits_floor` is the newest release that still supports the
runtimes given with `--floor`. `<release>` in Maven metadata and the top tag of a
repository can be a beta, so don't take those at face value.

If the project is already on a pre-release, move it to the final release once that is out.
Otherwise leave it alone; never downgrade.

Read the reference for the ecosystem at hand for commands and traps:
[JavaScript](references/javascript.md) · [Python](references/python.md) ·
[Gradle, Kotlin, Android](references/gradle.md) ·
[Rust, Dart, Swift, Go, Ruby, .NET, PHP](references/other-ecosystems.md)

## 4. Update

1. **Patch and minor updates** together, if there are any, then run the checks. If something
   breaks, split the batch to find the culprit.
2. **Major updates** one at a time, running the checks after each. Development tools that need
   no code change can go together. Move packages that are released together (React and its
   types, Kotlin and its compiler plugins, a framework and its plugins) in one step.

For every major, read the migration guide or changelog between the two versions first, then
search the code for each breaking change. Passing tests are not enough: the dangerous
changes are silent ones (a new default, stricter parsing, a different return type) in code
no test covers. To catch them, write a throwaway script outside the project that feeds the
code using the library a range of inputs, such as missing, empty, wrongly typed and invalid
values, run it against the updated project and against an untouched copy of the original
(`git archive HEAD` unpacked into a temporary directory), and compare. Preserve the old
behaviour where callers may rely on it, add a small regression test for it, and report the
rest.

- Edit manifests in their existing style: same range operator, ordering, comments and
  version-catalog keys. Raise the declared version, not only the lockfile.
- Let the package manager write the lockfile. Never edit it or delete it to start afresh;
  that moves unrelated transitive packages without anyone noticing.
- A peer or resolver conflict is information. Look for a compatible combination instead of
  silencing it with `--force`, `--legacy-peer-deps`, overrides or excludes.
- Fix the code, not the evidence: don't loosen or skip tests, disable lint rules or suppress
  type errors to get to green. Change a test only where it asserts the library's own old
  API or output, and mention it. If the error is inside a pinned library's own typings,
  relax the one compiler check involved and say so.
- Replace APIs the new version deprecates when the change is mechanical. Leave unrelated
  refactoring out.
- If a major can't be made to work with reasonable effort, go back to the newest version
  that does work and give the exact blocker. A green project with one package held back is
  better than a broken one.

## 5. Verify

- Install from the lockfile as CI does (`npm ci`, `uv sync --locked`, …), then run every
  check from the baseline and compare. New deprecation warnings count as findings.
- Run the "outdated" lookup again: whatever still shows up needs a reason in the report.
- Search docs, CI files and Dockerfiles for old version numbers and commands that the
  update made wrong, and correct them.
- Read the full diff. Only manifests, lockfiles, wrapper files and necessary migrations
  belong in it.

## 6. Report

One table with package, old version, new version and note (migrated, held back, major).
Then, briefly: code changes made for breaking changes and any behaviour that differs; what
was held back and what would unblock it; check results before and after, including failures
that were there already; checks you could not run. Don't commit unless asked.
