# JavaScript / TypeScript

Lockfile → manager: `package-lock.json` npm, `pnpm-lock.yaml` pnpm, `yarn.lock` yarn,
`bun.lock` bun. `packageManager` in `package.json` pins the manager's own version.

| | npm | pnpm | yarn (Berry) |
|---|---|---|---|
| Outdated | `npm outdated --long` | `pnpm outdated -r` | `yarn upgrade-interactive` |
| Within ranges | `npm update --save` | `pnpm update -r` | `yarn up -R '*'` |
| To a chosen version | `npm install pkg@^X` (`-D`, `-w name`) | `pnpm add pkg@^X` (`-D`, `--filter`) | `yarn up pkg@^X` |
| Clean install | `npm ci` | `pnpm install --frozen-lockfile` | `yarn install --immutable` |

- `npm outdated` exits 1 when anything is outdated; that is not an error.
- `npm install pkg@X` writes the default `^` prefix. For an exact pin add `--save-exact`; for
  `~` edit the manifest and run `npm install`.
- pnpm catalogs keep versions in `pnpm-workspace.yaml`; change them there, not in each package.

## Traps

- **`engines` is only a warning** in npm, so a package that needs a newer Node installs
  cleanly. Compare `npm view pkg@X engines` with the project's lowest supported Node. To
  find the newest version that fits, list them:
  `npm view 'pkg@>=5' version engines.node --json`.
- **`@types/node` follows the project's Node major**, not the newest one; types for a newer
  Node let calls compile that fail at run time. Other `@types/x` follow the major of `x`.
  Drop an `@types/x` when `x` now ships its own types.
- **ESM-only majors** (chalk 5, nanoid 4, execa 6, p-limit 4 and many more): `require()` of
  ESM works only from Node 20.19 / 22.12 and not with top-level await. In a CommonJS project
  check the floor; if it is lower, stay on the last CommonJS major rather than converting the
  project to ESM uninvited.
- **zod 3 → 4**: `.default(x)` now supplies the *output*, so after a `.transform()` the default
  is no longer transformed; use `.prefault(x)`. `error.errors` is `error.issues`,
  `required_error` is `error`, and `z.record()` takes two arguments.
- **commander 13+** rejects excess arguments; `.allowExcessArguments()` restores the old way.
- **TypeScript majors** often come before support in typescript-eslint, framework compilers
  and API-based tools. Check their peer ranges first. TypeScript 6 and 7 dropped
  `moduleResolution: node` (use `bundler`, which works with `module: commonjs`, or `nodenext`)
  and no longer load `@types/*` by themselves (`"types": ["node"]`).
- **ESLint** and its plugins move together, bounded by the plugins' peer ranges.
- `peerDependencies` of a published library are its promise to consumers: widen the range
  (`^18 || ^19`) after testing; don't replace it.
- Test on the oldest supported Node too. Without a version manager,
  `npx -y node@20.0.0 path/to/script.js` runs a downloaded one and installs nothing globally.
