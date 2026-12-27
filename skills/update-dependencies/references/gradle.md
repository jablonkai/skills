# Gradle, Kotlin, Android

Versions live in `gradle/libs.versions.toml`, `plugins {}` blocks (also in
`settings.gradle.kts`), `buildSrc/` or `build-logic/`, `gradle.properties`, and
`gradle/wrapper/gradle-wrapper.properties`. Gradle has no built-in "outdated" command: use
`latest_stable.py` with `maven:`, `plugin:` and `gradle:`, or `./gradlew dependencyUpdates` if
the project already applies the ben-manes plugin. Don't add that plugin just for this.

## Order

1. Wrapper. Go to the newest minor of the current major first and fix what
   `./gradlew build --warning-mode all` reports; those are what the next major removes.
   ```bash
   ./gradlew wrapper --gradle-version X --distribution-type bin && ./gradlew wrapper
   ```
   Run it twice: the second run updates the wrapper JAR and scripts. If
   `distributionSha256Sum` is set, pass the new one with `--gradle-distribution-sha256-sum`,
   taken from `https://services.gradle.org/distributions/gradle-X-bin.zip.sha256`. Follow
   its redirect (`curl -L`). The task creates `gradlew.bat` if the project had none; delete it then.
2. Android Gradle Plugin, together with the Gradle version it requires.
3. Kotlin with everything tied to the compiler: KSP, the Compose, serialization and other
   Kotlin compiler plugins, detekt.
4. Libraries.

The old Kotlin or Android plugin may not run on the next Gradle major. Then stop at the last
minor of the current major, update the plugins, and take the major afterwards. The Kotlin
docs list the newest Gradle each Kotlin version fully supports; mention it if you go past it.

## Traps

- **Pre-releases**: Maven's `<release>` and `<latest>` include betas, RCs and milestones.
- **KSP** used `<kotlin>-<ksp>` versions (`2.1.0-1.0.29`) up to Kotlin 2.2; since 2.3.0 it has
  its own version line. Check in its release notes that it supports the chosen Kotlin.
- **Variants** such as Guava's `-jre`/`-android` or kotlinx-datetime's `-0.6.x-compat` are
  parallel lines. Stay on the project's line.
- **BOMs** (Compose, Firebase, Ktor, JUnit): update the BOM and leave its members without
  versions.
- **`compileSdk` and AGP**: AndroidX releases can demand a newer `compileSdk`, which in turn
  needs a newer AGP. Raising `compileSdk` is safe for users; `minSdk` and `targetSdk` are the
  user's decision. For an AGP 8 → 9 migration use a dedicated skill if one is available.
- **`jvmTarget`**: a library built for a newer JVM than the project targets fails only for
  consumers on the old one. `latest_stable.py` shows the Java version under `needs` where the
  artifact publishes it; `--floor` has no Java option. Otherwise check the documentation.
- **kotlinx-datetime 0.7+** moved `Instant` and `Clock` to `kotlin.time`; `monthNumber` became
  `month.number`, with `import kotlinx.datetime.number`.
- **`kotlinOptions {}`** is gone from newer Kotlin plugins: use
  `kotlin { compilerOptions { jvmTarget = JvmTarget.JVM_17 } }`.
- **Dependency verification or locking** (`verification-metadata.xml`, `*.lockfile`): refresh
  with `--write-verification-metadata sha256` or `--write-locks`; don't turn it off.
- Build every target, not only the JVM one, and for Android the minified release variant.

Use `--console=plain` and filter the output. `./gradlew dependencyInsight --dependency NAME
--configuration runtimeClasspath` tells why a version was chosen.
