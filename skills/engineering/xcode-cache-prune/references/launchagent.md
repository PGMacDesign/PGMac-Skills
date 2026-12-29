# Installing the LaunchAgent

Read this only when the user has agreed to automate the sweep. Step 4 of `SKILL.md` covers the
conversation to have first; this file is the mechanics.

## Decide the categories before writing the file

The template ships with **only** `derived-orphans`, the one category that is provably
unreachable garbage. Everything else is opt-in, and each needs an explicit decision:

- **`ide-versions`** is excluded on purpose. Add it only if the user accepts a re-index on next
  IDE launch, and only after seeing a report they agree with. Note that it no longer touches
  the Application Support roots that hold settings (keymaps, code styles, plugin state); those
  need `ide-settings`, which does **not** belong in a scheduled job at all, since it deletes
  live configuration on the strength of an install scan nobody is watching.
- **`inrepo-builds`** costs a full rebuild in any checkout it touches. Reasonable for someone
  with many idle checkouts, unwelcome for someone who rotates between two or three actively.
  If their checkouts live outside the default roots, uncomment the `EnvironmentVariables`
  block in the template and set `XCODE_CACHE_PRUNE_ROOTS` (colon-separated absolute paths).
- **`sims`** is opt-in and never part of `all`. It deletes, by UDID, only simulators simctl
  marks unavailable whose runtime is not installed, and nothing if either simctl query
  fails. It is not free: each deleted simulator takes its installed apps and their data with
  it, and reinstalling the runtime does not bring them back. Leave it out of an unattended
  schedule unless the user has confirmed they don't need that data.

## Write it

1. Copy `assets/com.example.xcode-cache-prune.plist` to
   `~/Library/LaunchAgents/<label>.plist`.
2. Replace every `REPLACE_*` token. `launchd` does not expand `~`, so **every path must be
   absolute**. This is the single most common reason one of these silently never runs.
3. Pick a label the user can recognize months later, matching whatever convention their
   existing agents use (check `ls ~/Library/LaunchAgents` first and match it rather than
   inventing a new style).
4. If they already have maintenance agents, stagger the minute so two `du`/`rm` passes do not
   fight over disk.

## Validate, then load

```bash
plutil -lint ~/Library/LaunchAgents/<label>.plist
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/<label>.plist
launchctl print gui/$(id -u)/<label> | grep -E 'state|program'
```

A freshly loaded agent shows `state = not running` and `runs = 0`. That is correct: `RunAtLoad`
is false, so it waits for its first scheduled window.

## Prove it works without waiting a week

```bash
launchctl kickstart -p gui/$(id -u)/<label>
# kickstart returns as soon as the job is STARTED, not when it finishes, so wait for the
# log to actually grow before reading it or you will tail the previous run's output.
for _ in $(seq 30); do
  [ -s ~/Library/Logs/xcode-cache-prune.log ] && \
    [ -n "$(find ~/Library/Logs/xcode-cache-prune.log -mtime -1m 2>/dev/null)" ] && break
  sleep 2
done
tail -5 ~/Library/Logs/xcode-cache-prune.log
```

Doing this once is worth it. A scheduled job nobody has ever seen run is indistinguishable
from one that is silently broken.

## Removing it

Give the user these two lines whenever you install it. Opting into automation should never
feel irreversible:

```bash
launchctl bootout gui/$(id -u)/<label>
rm ~/Library/LaunchAgents/<label>.plist
```

## If it appears not to run

- **Absolute paths.** Re-check every path in the plist, including the log paths.
- **Which python.** `/usr/bin/python3` exists on stock macOS. A Homebrew or pyenv python may
  not be on `launchd`'s minimal `PATH`, so reference it absolutely if the user prefers one.
- **The log is the first place to look**, not `launchctl list`. The script writes there on
  every run, so an empty log means it never started.
- **Sleep.** `StartCalendarInterval` fires on next wake, not at the exact time, so a laptop
  that is closed on Sunday morning runs it Monday. That is expected, not a fault.
