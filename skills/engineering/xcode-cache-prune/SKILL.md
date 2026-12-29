---
name: xcode-cache-prune
description: "Finds and reclaims Xcode and IDE build caches nothing else cleans up, like DerivedData stranded by deleted git worktrees, and deletes only what you confirm."
when_to_use: "Use when a Mac used for iOS, macOS or Android development is low on disk space, when the user asks where their disk space went or why deleting worktrees and running `git worktree prune` freed nothing, when they mention DerivedData or Xcode caches eating their SSD, when old Android Studio or JetBrains versions left caches behind, or when a build fails with 'no space left on device'. The signal is wanting space back from build artifacts the user cannot point at, found by scanning. Also use when they want worktree removal that cleans up its DerivedData, or a scheduled sweep. Not for deleting a directory or file the user names, clearing the current project's build products (`xcodebuild clean`), `git clean`, general disk cleanup unrelated to build caches, or non-Mac machines."
license: MIT
metadata:
  version: "0.1.0"
  status: "beta"
  claude-app: "no"
---

# Xcode Cache Prune

Reclaim build caches that are provably dead and that no existing tool collects.

## Why this exists

Xcode's default build location is "Unique": DerivedData is keyed by project **path** and
stored under `~/Library`, outside the project. Three consequences follow, and together they
make this leak invisible:

1. **Deleting a git worktree strands its DerivedData permanently.** The cache lives outside
   the worktree, so removing the worktree cannot clean it, and the path it was keyed to
   never exists again. On a large iOS project that is 4-6 GB per worktree.
2. **`git worktree prune` does not help.** It only clears git's administrative metadata in
   `.git/worktrees/`. It never touches build output. Engineers who run it religiously still
   leak, which is exactly why this goes unnoticed for months.
3. **Xcode has no garbage collection.** There is a manual delete button and nothing else. No
   age policy, no orphan sweep.

The same mechanism fires when a repo is **moved or renamed**, not just deleted, since the key
is the path. A one-time reorganization of a workspace directory can strand every project's
cache at once.

A second, unrelated axis is worth checking at the same time: Android Studio and JetBrains
IDEs keep their cache **root** per version (`AndroidStudio2025.1.1`). Upgrading leaves the
old root behind, unreferenced, and nothing prunes it. This is often several GB and is the
part that pays off for Android engineers, who get nothing from a DerivedData sweep.

## Workflow

Work through these in order. The whole point is that the user decides what gets deleted, so
resist the urge to compress steps 1 and 2 into one action.

### 0. Scope check, in one breath

"Clean up my build folder" and "free up disk space" are ambiguous enough that this skill will
sometimes load when the user wanted something far simpler. Deciding that costs one question to
yourself, so ask it before scanning anything:

**Can the user point at what they want deleted?**

- **Yes** (they named a directory, a file, a project, or "this" build folder): they do not need
  this skill. Do the direct thing and say which tool you used. Scanning the whole machine in
  response to "delete the build folder" is a non-sequitur that wastes their time and looks like
  the skill is grinding for something to do.
- **No** (they know space is gone but not where, or they suspect build caches, or a build just
  died on disk space): that is what this skill is for. Continue to step 1.

Route the adjacent requests instead of absorbing them:

| The user wants | Correct tool | Not this skill because |
|---|---|---|
| this project's build products gone | `xcodebuild clean` or Xcode's Clean Build Folder | reachable and intentional, not orphaned |
| a named directory gone | `rm -rf -- "$target"`, after confirming the exact path | they already know the target |
| untracked files gone from a checkout | `git clean -fdx` (confirm first) | git's job, and it can delete real work |
| a worktree gone, plus its DerivedData | `scripts/git-wtrm` (step 3) | targeted removal, no scan needed |
| a stale worktree's git metadata gone | `git worktree prune` | metadata only, frees no disk |
| space back but they cannot say from where | **this skill** | only a scan can find orphans |

Routing to a direct tool does not mean skipping confirmation: read the resolved path back to
the user before deleting anything, and quote it (`-- "$target"`) so a space or a leading dash
cannot turn one deletion into another. The skill's promise not to delete without explicit
confirmation covers what it recommends, not only what it runs itself.

A reasonable middle case: someone asks to clear a named build folder *and* mentions being out
of disk space. Do the direct thing they asked for first, then offer the scan in one sentence
rather than substituting it for their request.

### 1. Report

```bash
python3 <skill>/scripts/audit.py
```

It classifies everything into path-keyed orphans, duplicate in-repo build trees, stale IDE
version roots, and simulators whose runtime is uninstalled, prints what it will never touch
and why, and totals what is reclaimable.
Pass `--json` if you need to reason over the output programmatically.

The in-repo scan looks under the usual checkout folders in the home directory (`~/Developer`,
`~/Projects`, `~/src`, `~/code` and similar). If the user keeps checkouts somewhere else, add
those roots with `XCODE_CACHE_PRUNE_ROOTS`, colon-separated, `~` expanded, absolute paths only:

```bash
XCODE_CACHE_PRUNE_ROOTS="~/Work/clients:/Volumes/Fast/repos" python3 <skill>/scripts/audit.py
```

Present the findings grouped the way the script does, and give the user the totals. Lead with
whichever category actually holds the bytes on their machine rather than assuming it is
DerivedData: on a machine that recently upgraded Android Studio, the IDE roots may dominate.

If nothing is reclaimable, say so plainly and stop. A clean report is a useful answer.

### 2. Ask before deleting

Ask which categories to clear, and name the concrete consequence of each so the choice is
informed:

| Category | What it deletes | Cost of deleting |
|---|---|---|
| `derived-orphans` | DerivedData whose project folder is gone | none, it is unreachable garbage |
| `inrepo-builds` | duplicate `<checkout>/build` trees | next build in that checkout is a full rebuild |
| `ide-versions` | **cache** roots for IDE versions proven upgraded away from, keeping any `LocalHistory` inside | a re-index on next launch |
| `ide-settings` | stale roots under Application Support only (pair it with `ide-versions` for both) | loses keymaps, code styles, plugin state if the version is not really retired |
| `sims` (opt-in) | simulators simctl marks unavailable whose runtime is not installed, deleted one by one by UDID | each simulator's installed apps, their data and device state, for good; reinstalling that runtime would have made the devices usable again, but empty |

Then apply exactly what they chose:

```bash
python3 <skill>/scripts/audit.py --apply derived-orphans ide-versions
```

`all` is accepted for the impatient, and covers the first three rows. `ide-settings` and
`sims` are deliberately outside `all` and have to be named, though they compose with it
(`--apply all ide-settings sims` does everything). The `ide-settings` roots hold live IDE
configuration, the only thing here a rebuild cannot recreate, and the `stale` verdict behind them depends on having found
every installed copy of that IDE. When a settings-holding root is skipped for that reason,
`--apply` prints a `kept` line naming it, so the choice is visible rather than silent. Report
the reclaimed total and the free space after. Only deletions that verifiably completed count
toward that total; anything that could not be fully removed prints a `FAILED` line and the
script exits 1, so tell the user which paths need a look.

`sims` stays out of `all` because deleting a simulator also deletes its installed apps and
their data, which reinstalling the runtime does not bring back. Before naming it, ask whether
any of those simulators hold app data or test fixtures the user still wants. It acts through
`simctl`, never uses `simctl delete unavailable` (that also removes devices unavailable for
other reasons), and deletes nothing if either simctl inventory query fails.

The report may also list IDE roots marked `?`. Those are versions whose product was not found
in `/Applications`, `~/Applications`, or the JetBrains Toolbox root (`~/Library/Application
Support/JetBrains/Toolbox/apps`, scanned at both the depths Toolbox 1.x and 2.x use), so the
script cannot tell "uninstalled" from "installed somewhere I did not look". Also marked `?`:
roots of a product installed with a version that cannot be compared (JetBrains EAP builds
report versions like `EAP IU-253.17525.95`) when the bundle has no `product-info.json` naming
its data folder, and any version-named root that is a symlink. They are never deleted by
`--apply`. Surface them to the user and let them decide, since the downside of
guessing wrong is deleting a live IDE's settings.

The report may also list DerivedData marked `offline`, meaning its project sits on a volume
that is not mounted right now, its project path exists but cannot be read (permissions or
macOS privacy controls), or its `.xcodeproj`/`.xcworkspace` is missing while the project
folder still exists (CocoaPods, XcodeGen, Tuist and CMake generate those files, often
gitignored); the line gives the reason. Neither can be told apart from a deleted
project safely, so those are reported and never swept. Tell the user to plug the volume in, or
grant access, and re-run if they want a verdict.

DerivedData marked `?` has no readable `WorkspacePath`, so nothing ties it to a project. It is
reported and never deleted; the user can remove it by hand if they recognize it.

In-repo `build/` trees are listed as `skip`, with the reason, and never swept when they hold
anything besides what `xcodebuild -derivedDataPath build` writes at the top level, when git
tracks any file inside them, when git cannot say, or when it is unclear whether `xcodebuild`
is running.

### 3. Offer prevention, which matters more than the sweep

A sweep is remedial. The leak is worth closing at the source, because a burst of parallel
worktree sessions can fill a disk between sweeps.

`scripts/git-wtrm` is a `git worktree remove` wrapper: it records the DerivedData keyed into
a worktree **before** the checkout disappears (afterwards it can no longer be attributed),
removes the worktree, then deletes that DerivedData. Install it anywhere on `PATH`
named `git-wtrm` and it becomes `git wtrm <worktree>`:

```bash
mkdir -p ~/.local/bin   # may not exist on a fresh account, and `install` will not create it
install -m 755 <skill>/scripts/git-wtrm ~/.local/bin/git-wtrm
```

Confirm `~/.local/bin` is on the user's `PATH` before telling them `git wtrm` works; if it is
not, `git` will report the subcommand as unknown and the install will look like it failed.

Its guards are worth explaining when you offer it, because they are the reason it is safe to
adopt: it refuses to remove the worktree you are standing in (even through a symlink),
refuses the main checkout, refuses a bare name that matches more than one worktree (pass the
full path instead), never runs a repo-wide `git worktree prune` (which would drop records for
worktrees on an unplugged drive), and if `git worktree remove` fails for any reason (dirty tree, locked worktree) it leaves the
DerivedData alone rather than orphaning it for a worktree that still exists.

Suggest this to anyone using worktrees at all, and especially to anyone running parallel
agent sessions, where worktrees are created and destroyed constantly.

`git-wtrm` only covers removals a person drives. When a coding agent removes worktrees on
its own, nothing calls the wrapper, so the orphans still accumulate. For that case, run
`audit.py --apply derived-orphans` after a batch of agent sessions, or schedule it (step 4).
That category alone is a few plist reads rather than the full sweep, so it is cheap to run
often.

### 4. Offer automation, with the tradeoffs stated

Only after a successful clear, ask whether they want this to run automatically. Do not
install anything without agreement, and do not present it as obviously a good idea. Give them
the real picture:

**In favor:** the leak is continuous and invisible, so a weekly sweep keeps a dev machine off
the cliff without anyone remembering to care.

**Against, and be specific:**
- It deletes build caches **silently, while they are away**. The first build after a sweep can
  be a long full rebuild, which is unwelcome right before a demo or a release.
- A LaunchAgent is easy to forget. Months later, an unexplained slow build has a cause nobody
  remembers installing.
- It only helps between the moment garbage is created and the next scheduled run, so it is
  strictly worse than `git wtrm` for the worktree case. Prevention first, automation second.
- Anything scheduled deserves a log. The template writes one, and they should know where.

If they want it, read `references/launchagent.md` and follow it: fill in
`assets/com.example.xcode-cache-prune.plist` with their real paths, write it to
`~/Library/LaunchAgents/`, validate with `plutil -lint`, and load it. Tell them the exact
`launchctl` command to remove it again, so opting in never feels like a trap.

If they decline, mention they can run `audit.py` by hand whenever the disk gets tight, and
leave it there.

## What this never deletes, and why

Say this out loud when reporting, because a cache pruner that cannot explain its boundaries
does not deserve to be trusted with `rm -rf`:

- **`DerivedData/*.noindex`**: `ModuleCache`, `SymbolCache`, `SDKStatCaches`,
  `CompilationCache` sit in the same directory but are shared across every project and
  actively used. A naive "empty DerivedData" wipes them.
- **`Xcode/Archives`**: holds dSYMs for builds already shipped to TestFlight or the App
  Store. Deleting them destroys symbolication for crash reports from released versions.
- **`iOS DeviceSupport`**: re-downloaded only when that exact device and OS build
  reconnects, which is painful to discover mid-debugging.
- **Live DerivedData**: any entry whose project path still exists.
- **DerivedData whose project might still exist**: on an unmounted volume, behind a path that
  cannot be read, or with only the generated `.xcodeproj`/`.xcworkspace` missing from a
  folder that is still there. An unplugged drive, a permission error, a regenerating
  workspace and a deleted project can all look like "not there", and a scheduled sweep runs
  without asking, so these are reported as `offline` and left alone. Only a definite "no
  such file" for the project folder, on a mounted volume, counts as gone.
- **DerivedData that names no project**: an entry with a missing or unreadable `info.plist`
  cannot be tied to anything, and age alone is not proof (an idle project's cache is old
  too), so it is reported as `?` and left alone.
- **In-repo `build/` trees holding anything else, or any git-tracked file**: `Build/Products`
  inside proves Xcode wrote there, not that everything there is Xcode's.
- **Symlinked IDE roots**: never followed, since deleting through one deletes its target.
- **Stale IDE roots that hold settings**: reported and excluded from `all`. Removing one takes
  the explicit `ide-settings` category, because "stale" rests on finding every installed copy
  of that IDE and settings are the one thing here a rebuild cannot recreate.
- **JetBrains `LocalHistory`**: per-file edit history inside a cache root. When a stale cache
  root is removed, `LocalHistory` is kept, since nothing can regenerate it.
- **Content-addressed stores**: SwiftPM, Gradle, Yarn, pnpm, uv, Playwright. These are keyed
  by dependency, not by path, so they are reused across every checkout rather than
  duplicated. They are often large and look tempting; they are not leaking.
- **Claude Code transcripts** (`~/.claude/projects`): session history has reference value far
  beyond its size. Out of scope here by design.

## Notes

- In-repo build trees younger than 3 days are skipped, so a session in flight keeps its
  incremental state. Orphaned DerivedData needs no age guard: its project folder is already
  gone, so nothing can be writing to it.
- The in-repo sweep gates on the `xcodebuild` CLI, not on `Xcode.app`. Xcode writes to its own
  DerivedData under `~/Library` and never to a `-derivedDataPath build` tree, so treating an
  open editor as an active build would mean that step never runs on a working machine.
- Requires macOS with Xcode command line tools. Python 3 stdlib only, no dependencies.

## Scripts

Both live in `scripts/`. Neither installs anything, and neither uses the network.

- **`audit.py`** (Python 3 standard library): read-only by default. It reads DerivedData
  `info.plist` files, app bundle versions and `product-info.json`, `xcrun simctl list`
  output and `git ls-files` for checkouts, and sizes trees with `du`. It deletes only the
  categories named after `--apply`; `xcrun simctl delete <udid>` runs only for the opt-in
  `sims` category. Reads `XCODE_CACHE_PRUNE_ROOTS` for extra
  search roots. Exits 1 if any deletion failed.
- **`git-wtrm`** (POSIX `sh`): removes one worktree and its DerivedData, after printing what it
  will free and asking `[y/N]` (skipped only with `--yes`). Exits 1 and lists what is left if
  any DerivedData could not be deleted. It stays in this folder unless the
  user agrees to copy it onto their `PATH` in step 3.

`assets/com.example.xcode-cache-prune.plist` is a LaunchAgent template, installed only if the
user opts into automation in step 4.
