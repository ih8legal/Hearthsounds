---
name: android-app-build
description: "Use when starting or changing any Android app, including LSPosed modules: Kotlin, Material 3, GitHub Actions CI, a shared signing key from secrets, debug branches, and the reusable module log viewer."
---

# Android app build

Defaults for the user's Android projects. Language: **Kotlin**. Design language: **Material 3**. Every project that produces an APK, LSPosed modules included, follows the CI and signing sections below. For an LSPosed module also use `lsposed-module-workflow`, which sends you back here for CI and signing, and for the UI only when the module actually has one.

## 1. Project defaults

- Kotlin, Gradle Kotlin DSL, a version catalog (`gradle/libs.versions.toml`), a committed Gradle wrapper. Copy AGP and Gradle versions from a sibling project that builds, not from memory.
- `minSdk` 30, `targetSdk` 36, `compileSdk` release(37) was what worked. Check the sibling project first.
- Force-add `gradle/wrapper/gradle-wrapper.jar` when `.gitignore` has `*.jar`.
- Keep one place for the package name and version (`gradle.properties`), and generate anything else from it.
- A `-Pversion.name=...` override lets CI stamp builds with the run number and short commit hash, so a tester can tell which build is installed.
- Annotate lambda types where the last expression may return something other than `Unit` (`val f: () -> Unit = { ...; Unit }`). This broke a build once.

## 2. Material 3

- Compose: Material 3 (the adblock settings app uses the Expressive components) with dynamic color. Views: Material Components, `Theme.Material3.DayNight.NoActionBar`, `DynamicColors.applyToActivitiesIfAvailable(application)`.
- Edge to edge is forced at targetSdk 36. Pad content for system bars and display cutouts or the app draws under them.
- Settings screens: one filled card per group, switches that write straight away, dependent controls disabled (not hidden) when they don't apply, "(restart)" in the label for values read only at startup, and a clear connected / not connected status card when a service is needed.
- Where an app already has settings, match its style and add to it rather than inventing a separate screen.

## 3. GitHub Actions CI

There is no local Android SDK or Gradle download in the agent sandbox (Maven, Google and Gradle hosts are blocked), so **GitHub Actions on the user's fork is the compiler**. Push, then poll.

Workflow shape (templates in `references/workflows/`):
- `signed-build.template.yml`: the one to start from. Triggers on `main`, `debug/**` and `feat/**` pushes and on PRs. Also `workflow_dispatch`.
- `lsposed-build.flexboard.yml`: the working example for a module that lives in a subfolder (`defaults.run.working-directory`, `build-root-directory`, `paths:` filter).
- `debug-apk.adblock.yml`: debug branches produce an installable APK on every push.
- `ci.adblock.yml`: the fuller gate (wrapper validation, ktlint, unit tests, lint, assemble, project-specific APK checks).

Conventions that held up:
- `permissions: contents: read`. `concurrency` with `cancel-in-progress` so stale runs stop.
- `actions/setup-java` Temurin 21; `gradle/actions/setup-gradle` for caching; `gradle/actions/wrapper-validation` in the full gate.
- Run `./gradlew --no-daemon :app:assembleDebug :app:assembleRelease`; upload `**/build/outputs/apk/**/*.apk` with `actions/upload-artifact`.
- Add `paths:` filters when the Android project is one folder of a bigger repo, and include the workflow file itself in the filter.
- Upstream contributions: one feature per branch and PR, PR branches `feat/*`, test builds from `debug/**`, never mix them. Follow each repo's own AGENTS.md or CONTRIBUTING.

Reading CI from the sandbox (GraphQL and the artifact blob host are blocked; repo-scoped REST works):
```
gh api repos/OWNER/REPO/actions/runs --jq '.workflow_runs[0]|[.id,.head_sha[0:7],.status,.conclusion]|join(" ")'
gh api repos/OWNER/REPO/actions/runs/RUN_ID/jobs --jq '.jobs[0].id'
gh api repos/OWNER/REPO/actions/jobs/JOB_ID/logs | grep -E ' e: |error:|FAILED|What went wrong' -A3
```
Kotlin compile errors appear as `e: file:///...` lines. Poll in short loops (under about 2 minutes per command). Don't try other hosts when one is refused, and you cannot download the built APK here: the user installs it from the Actions artifact.

Commits: `git commit -F file` (inline `-m` with backticks has eaten text), one fix per commit, and end with the attribution lines the session gives. Say plainly what is verified (compiles in CI) and what is not (seen working on a device).

## 4. Signing secrets (every APK project)

Goal: any build, debug or release, from any branch, installs over any other build, because they are all signed with the same key. That removes the uninstall-and-reinstall step (and the lost app data) from testing.

**One shared key, never a new one per project.** A new key per project would defeat the point. Before generating anything, check whether the user already has the key: ask them to attach `shared-signing.jks` (the sandbox is ephemeral and does not remember it). Only generate a new one when they have none.

**Generating it is the agent's job, and the files go straight to the chat.** `keytool` and `openssl` exist in the sandbox:
1. Run `references/make-signing-files.sh OUT_DIR owner/repo ...` with `OUT_DIR` outside any git repo (the scratchpad). It makes a random 24-character password, the keystore, `signing-secrets.txt` (the four values) and `set-secrets.sh` (a `gh secret set` line per repo).
2. **Send all three files to the user with `SendUserFile`** as soon as they exist (display `attach`), and say in one line that the `.jks` is the identity of every app signed with it, so they should keep a private backup. Do not paste the values into the message text, and never commit, publish or put them in an artifact.
3. Tell the user how to finish: run `set-secrets.sh` on their own machine (or paste the values in each repo's Settings > Secrets and variables > Actions). The agent has no way to create GitHub secrets itself unless the session was given push access; do not claim they were set until a workflow run proves the signing step worked.
4. Delete the generated files from the sandbox after sending.

Wire-up, all in `references/`:
1. `make-signing-files.sh`: above. (`new-signing-key.sh` is the interactive version, for a user generating the key on their own machine.)
2. `signing.gradle.kts.txt`: a `signingConfigs` block that reads the values from environment variables and applies to both `debug` and `release`. With the variables missing it does nothing, so a fresh clone and fork PRs still build with the default debug key.
3. `signed-build.template.yml`: decodes `KEYSTORE_BASE64` into `$RUNNER_TEMP`, exports `KEYSTORE_PATH`, and passes the other three to Gradle. `secrets` can't be tested directly in an `if`, so the step maps it into `env` first. Pull requests from forks get no secrets, so they build with the default debug key; that is expected.

Existing pattern to migrate away from: the adblock fork commits a throwaway `.github/debug.keystore` and copies it to `~/.android/debug.keystore` in CI. It works for installing over the previous build, but the key is public, so it is only acceptable for debug builds and should be replaced by the secrets above.

Moving an already-installed app to the shared key changes its signature once: the user must uninstall the old build one time. Say so before the first signed build. For LSPosed modules this also means re-enabling the module and its scope afterwards.

Use the same signing config for LSPosed modules; nothing about the module build differs.

## 5. In-app log viewer

A finished, tested log screen from the adblock fork (branch `debug/log-viewer`), kept in `references/log-viewer/` as `.kt.txt` files (rename to `.kt`). Use it for any module or app where on-device logs are the only way to debug. It was the thing that made testing on the user's phone possible.

What it does: reads the module's lines as root, parses them, and shows them in a Material 3 screen with search, a minimum-level filter (all / warnings / errors), a wrap toggle, per-line and whole-log copy, refresh, jump to oldest/newest, a "no lines" state and a "root denied" state.

Pieces:
- `ModuleLog.kt`: `LogEntry`, `ModuleLogState`, and `parseModuleLog`. Understands both `logcat -d` lines and the LSPosed module-log format, and keeps lines it cannot parse instead of hiding them. Change `MODULE_LOG_TAG` to the project's tag.
- `ModuleLogReader.kt`: runs one `su -c` script (module log glob `/data/adb/*/log/modules_*.log`, an optional discovery file, `logcat -d -s TAG:V`), requires a marker line to prove the shell started, times out after 20 s, and returns `Denied` or `Lines`. The process starter is injectable, which is what the test uses. The glob is a glob because the LSPosed directory name differs between forks.
- `ModuleLogViewModel.kt`: `StateFlow<ModuleLogState>`, one refresh at a time.
- `ModuleLogScreen.kt`: the Compose screen (about 450 lines). It imports a `DetailScaffold` and string resources from the source project; supply equivalents. `log-strings.xml.txt` has the strings.
- `ModuleLogTest.kt`: parser tests; port them with the tag change.
- `Logger.kt`: the module side. LSPosed's own log buffer rotates and drops lines, so important lines are also appended to a file in the target app's data directory (size-capped), which the reader picks up. Keep that file fallback for anything that has to be diagnosed after the fact.

Adapting it:
1. Rename the packages and `MODULE_LOG_TAG`; point the reader's script at the project's log file path (or drop the discovery file).
2. Flexboard's own `Logger` writes through `module.log` with tag `Flexboard`; add the file fallback if lines go missing.
3. This is a Compose screen. A Views project needs the same data layer (`ModuleLog`, `ModuleLogReader`) with a `RecyclerView` on top.
4. **Licence:** the code comes from `hxreborn/playstore-adblock`, which is GPL-3.0. Reusing it in another project means that project must be GPL-3.0 compatible. Tell the user before copying it into anything else.

## 6. Quality gates worth copying

From the adblock project's CI: `ktlintCheck`, unit tests per flavor, `lint` on release variants, and a script that inspects the built APK (checks the module entry files exist and that obfuscation mapping keeps what hooks need). Add the equivalent for any project with a checkable invariant; a gate that cannot fail is not a gate, and a failing unrelated lane must be fixed or deleted.
