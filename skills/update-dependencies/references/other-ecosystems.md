# Rust, Dart, Swift, Go, Ruby, .NET, PHP

## Rust

- `cargo update --dry-run --verbose` lists newer versions, including those outside the
  declared ranges. `cargo update` stays within them; for a new major edit `Cargo.toml` (or
  use `cargo upgrade --incompatible` if cargo-edit is installed).
- Versions may be in `[workspace.dependencies]`. In 0.x every minor is breaking.
- `rust-version` is the floor. Resolver 3 prefers versions that fit it, older ones don't.
- Two majors of one crate in the graph give "expected X, found X" type errors. Find them with
  `cargo tree -d`, and update crates that share public types together.
- Check with `cargo clippy --all-targets --all-features` and `cargo test --all-features`.

## Dart and Flutter

- `dart pub outdated` (or `flutter pub outdated`): *Resolvable* is the newest that works with
  the other constraints; *Latest* may be blocked by another package or the SDK. Both
  are for the SDK installed here, not the oldest one `pubspec.yaml` allows: check that with
  `--floor sdk=X`. The lockfile may already demand a newer SDK than `pubspec.yaml` promises.
- `dart pub upgrade --tighten` for compatible updates, `--major-versions` for majors; name
  packages to go one at a time.
- Flutter pins some packages (`intl`, `collection`, `meta`): don't fight it with
  `dependency_overrides`.
- Regenerate generated code (`dart run build_runner build`), then `dart fix --dry-run`,
  `dart analyze` and the tests.

## Swift and CocoaPods

- SwiftPM: `swift package update` stays within the ranges in `Package.swift`; raise `from:`
  for a new major. `latest_stable.py git:owner/repo` finds the newest stable tag.
- Xcode projects keep ranges in `project.pbxproj` and the lock in
  `*.xcodeproj/project.xcworkspace/xcshareddata/swiftpm/Package.resolved`. Resolve with
  `xcodebuild -resolvePackageDependencies`.
- CocoaPods: `pod outdated`, then `pod update NAME`. A bare `pod update` moves everything.
- Check that the new `platforms:` minimum is not above the app's deployment target.

## Go

- `go list -m -u all` shows updates within a major; `go get pkg@latest`, then `go mod tidy`.
- From v2 a major is a new module path (`/v5`): imports change too, and `go list -u` never
  shows it. `latest_stable.py go:MODULE` does.
- `go get` can raise the `go` directive. That is the runtime floor, so check the diff.

## Ruby

- `bundle outdated --only-explicit`, `bundle update --conservative GEM`. Avoid a bare
  `bundle update`.
- Take Rails one minor at a time, with `bin/rails app:update` and its deprecations.

## .NET

- `dotnet list package --outdated`, then `dotnet add package NAME --version X`. With central
  management the versions are in `Directory.Packages.props`.
- `Microsoft.Extensions.*`, ASP.NET Core and EF Core follow the major of `TargetFramework`.

## PHP

- `composer outdated --direct`, then `composer require vendor/pkg:^X -W`. The floor is
  `require.php` and `config.platform.php`. Don't use `--ignore-platform-reqs`.
