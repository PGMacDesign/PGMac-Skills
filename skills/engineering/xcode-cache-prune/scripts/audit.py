#!/usr/bin/env python3
"""Find Xcode/IDE build caches that nothing else will ever reclaim.

Two independent failure modes, reported separately because the fix and the risk differ:

  PATH-KEYED     The cache lives OUTSIDE the project but is keyed to its path. Xcode's
                 default build location is "Unique", so every checkout path gets its own
                 multi-GB DerivedData tree under ~/Library. Delete a git worktree (or move
                 a repo) and that tree is stranded forever: `git worktree prune` only
                 clears git's own bookkeeping in .git/worktrees and never touches build
                 output, and Xcode has no garbage collection at all.

  VERSION-KEYED  The cache ROOT is per tool version (AndroidStudio2025.1.1, ...).
                 Upgrading the IDE leaves the old root behind, unreferenced.

Read-only unless --apply is passed. Deliberately never touches:
  * DerivedData/*.noindex   ModuleCache/SymbolCache/SDKStatCaches/CompilationCache are
                            SHARED across every project and actively used.
  * offline-volume caches   a project on an unmounted volume is indistinguishable from a
                            deleted one by path alone, so those are reported, not swept.
  * unattributable caches   DerivedData with no readable WorkspacePath, and projects whose
                            path cannot be stat'ed, are reported, never swept.
  * JetBrains LocalHistory  kept inside a stale cache root that is otherwise removed.
  * Xcode/Archives          holds dSYMs for shipped builds; losing them means losing
                            symbolication for releases already in the wild.
  * iOS DeviceSupport       re-downloaded only when that exact device+OS reconnects.
  * content-addressed stores (SwiftPM, Gradle, Yarn, pnpm, uv, Playwright) which are
                            keyed by dependency, not by path, so they are reused rather
                            than duplicated and are not leaking.

Usage:
  audit.py                       human-readable report
  audit.py --json                machine-readable (for tooling)
  audit.py --apply CATEGORY...   delete; categories: derived-orphans ide-versions
                                 inrepo-builds  (or: all)
                                 ide-settings and sims are opt-in only, never part of `all`

Environment:
  XCODE_CACHE_PRUNE_ROOTS        extra checkout roots for the in-repo build scan,
                                 colon-separated, `~` expanded, absolute paths only
"""
from __future__ import annotations

import argparse
import json
import plistlib
import re
import os
import shutil
import subprocess
import time
import sys
from pathlib import Path

HOME = Path.home()
DERIVED = HOME / "Library/Developer/Xcode/DerivedData"
# An in-repo build tree younger than this may belong to a build in flight. Orphaned
# DerivedData needs no such guard: its project path is already gone, so nothing can be
# writing to it.
MIN_AGE_DAYS = 3
# Where checkouts live. Both spellings are listed for the names whose capitalization varies,
# because a case-sensitive volume (not the macOS default) treats ~/code and ~/Code as
# different directories. find_inrepo_builds dedupes by inode, so on a normal case-insensitive
# volume the variants collapse to one scan and cost nothing.
DEFAULT_ROOT_NAMES = (
    "Development", "Developer", "Projects", "projects",
    "src", "code", "Code", "work", "Work", "repos",
)


def search_roots():
    """Default roots plus any listed in XCODE_CACHE_PRUNE_ROOTS.

    Checkout layouts are personal, so a fixed list always misses someone's. Relative entries
    are dropped rather than resolved: under launchd the working directory is `/`, so a
    relative root would silently scan somewhere other than what was meant.
    """
    roots = [HOME / name for name in DEFAULT_ROOT_NAMES]
    for raw in os.environ.get("XCODE_CACHE_PRUNE_ROOTS", "").split(":"):
        raw = raw.strip()
        if not raw:
            continue
        p = Path(os.path.expanduser(raw))
        if p.is_absolute():
            roots.append(p)
        else:
            print(f"ignoring relative XCODE_CACHE_PRUNE_ROOTS entry: {raw}", file=sys.stderr)
    return roots


SEARCH_ROOTS = search_roots()

# What `xcodebuild -derivedDataPath build` writes at the top of that directory. A `build/`
# holding anything else was not made by that command alone, so it is reported, never swept.
DERIVED_DATA_CHILDREN = {
    "Build", "Index", "Index.noindex", "Logs", "ModuleCache.noindex", "SourcePackages",
    "SDKStatCaches.noindex", "CompilationCache.noindex", "SymbolCache.noindex",
    "info.plist", ".DS_Store",
}
# Kept when a stale IDE cache root is removed. JetBrains stores per-file edit history here,
# which nothing can regenerate.
PRESERVED_IDE_CHILDREN = ("LocalHistory",)

# `.app` scan locations, each with the glob depths its layout actually uses. Bounded patterns
# rather than `**` so the walk never descends into a bundle's own contents.
APP_SCAN_ROOTS = [
    (Path("/Applications"), ("*.app", "*/*.app")),
    (HOME / "Applications", ("*.app", "*/*.app")),
    # JetBrains Toolbox installs into a root it manages itself, and only creates an
    # ~/Applications shortcut while that option is left on, so a Toolbox-managed IDE can be
    # invisible to both roots above. Depth differs by Toolbox generation: 2.x uses
    # apps/<id>/<Product>.app, 1.x uses apps/<Product>/ch-0/<build>/<Product>.app.
    (HOME / "Library/Application Support/JetBrains/Toolbox/apps",
     ("*/*.app", "*/*/*/*.app")),
]

PROTECTED = ("Archives", "iOS DeviceSupport", "watchOS DeviceSupport", "tvOS DeviceSupport")
SHARED_STORES = [
    ("~/.gradle/caches", "content-addressed by dependency + build-cache key"),
    ("~/Library/Caches/org.swift.swiftpm", "content-addressed by package revision"),
    ("~/Library/Caches/Yarn", "content-addressed by package + version"),
    ("~/Library/Caches/pnpm", "content-addressed store"),
    ("~/.cache/uv", "content-addressed store"),
    ("~/Library/Caches/ms-playwright", "keyed by browser build, not by project"),
]


def mb(path: Path) -> int:
    try:
        out = subprocess.run(["du", "-sm", str(path)], capture_output=True, text=True, timeout=180)
        return int(out.stdout.split()[0]) if out.stdout.strip() else 0
    except Exception:
        return 0


def short(p) -> str:
    return str(p).replace(str(HOME), "~")


def recently_touched(path: Path, days: int) -> bool:
    """True if ANY entry in the tree was modified within `days`.

    Checking the top-level directory alone is not enough: a directory's mtime changes only
    when its DIRECT entries are added or removed, so a build that rewrites files deeper
    inside (the normal case for `build/Build/Products/...`) leaves the parent looking
    untouched. Verified: after a nested-only write, the parent still reported 10 days old,
    so a top-level check would have called an actively-used tree reclaimable.

    Walks with an early exit on the first recent entry, so the common "this tree is in use"
    answer is cheap. Implemented with os.scandir rather than `find -newermt` because `find`
    dialects differ (bfs, for one, rejects relative timestamps).
    """
    cutoff = time.time() - days * 86400
    stack = [path]
    while stack:
        current = stack.pop()
        try:
            with os.scandir(current) as entries:
                for entry in entries:
                    try:
                        if entry.stat(follow_symlinks=False).st_mtime > cutoff:
                            return True
                        if entry.is_dir(follow_symlinks=False):
                            stack.append(entry.path)
                    except OSError:
                        continue
        except OSError:
            continue
    return False


def volume_offline(path) -> bool:
    """True when `path` sits on a volume that is not currently mounted.

    `Path.exists()` cannot tell "this project was deleted" from "its disk is unplugged": both
    are False. That distinction decides whether DerivedData is garbage, and an unattended run
    (the LaunchAgent) applies `derived-orphans` without asking, so without this an unplugged drive would
    cost a full rebuild of a project that still exists.

    macOS mounts every external and network volume under /Volumes, so only those paths can go
    offline. `/Volumes/<name>` is a symlink for the boot volume and a real mount point for
    anything attached; a plain directory means a stub left behind by a failed or forced
    unmount, which counts as offline because guessing wrong costs a rebuild.
    """
    parts = Path(path).parts
    if len(parts) < 3 or parts[1] != "Volumes":
        return False
    vol = Path(*parts[:3])
    try:
        os.lstat(vol)
    except FileNotFoundError:
        return True
    except OSError:
        # Unreadable counts as offline: that bucket is never deleted.
        return True
    return not (vol.is_symlink() or os.path.ismount(vol))


def project_state(workspace: str) -> str:
    """'live', 'gone', 'offline' or 'unreadable' for a DerivedData entry's project path.

    `Path.exists()` is not used because it disagrees with itself across Python versions on a
    permission or privacy error: 3.12 and older raise, 3.13 and newer return False. False
    makes a live project look deleted and its cache gets swept, so only a definite
    not-found counts as gone, and every other error lands in a bucket that is never deleted.

    A missing `.xcodeproj` or `.xcworkspace` whose folder still exists is 'generated', not
    gone: CocoaPods, XcodeGen, Tuist and CMake write those files and they are often
    gitignored, so a clean checkout or a regeneration in progress briefly has none. A
    deleted worktree or moved repo takes the folder with it, which is what still counts as
    gone. Folder-style paths (Swift packages) have no such case and are judged as before.
    """
    try:
        os.stat(workspace)
        return "live"
    except (FileNotFoundError, NotADirectoryError):
        pass
    except (OSError, ValueError):
        return "unreadable"
    if workspace.rstrip("/").endswith((".xcodeproj", ".xcworkspace")):
        try:
            os.stat(os.path.dirname(workspace.rstrip("/")))
            return "generated"
        except (FileNotFoundError, NotADirectoryError):
            pass
        except (OSError, ValueError):
            return "unreadable"
    return "offline" if volume_offline(workspace) else "gone"


def remove(path, keep=()) -> bool:
    """Delete `path`, or with `keep` every child except those names. True only if every
    targeted entry is actually gone, so callers never count a failed delete as reclaimed."""
    path = Path(path)
    # Recheck right before deleting: a root that became a symlink since the scan would make
    # iterdir() walk, and delete inside, whatever it points at.
    if os.path.islink(path):
        return False
    if keep:
        try:
            targets = [c for c in path.iterdir() if c.name not in keep]
        except OSError:
            return False
    else:
        targets = [path]
    for t in targets:
        if t.is_dir() and not t.is_symlink():
            shutil.rmtree(t, ignore_errors=True)
        else:
            try:
                t.unlink()
            except OSError:
                pass
    return not any(os.path.lexists(t) for t in targets)


def xcodebuild_running() -> bool:
    # Gate on the CLI only. Xcode.app writes to its own DerivedData under ~/Library and
    # never to a `-derivedDataPath build` tree, so treating an open editor as an active
    # build would mean in-repo pruning never runs on a working machine.
    # pgrep exits 0 for a match and 1 for none; anything else (or no pgrep at all) means the
    # answer is unknown, which counts as busy so the in-repo sweep waits for a clear answer.
    try:
        return subprocess.run(["pgrep", "-qx", "xcodebuild"]).returncode != 1
    except OSError:
        return True


def git_tracked_under(tree: Path):
    """None if nothing under `tree` is tracked by git, otherwise a reason to keep it.

    The top-level allowlist cannot see a tracked file deeper down (`build/Build/README.md`),
    and deleting the tree would delete it. Any git answer other than "not a repository" or
    an empty file list is treated as a reason to keep the tree.
    """
    try:
        probe = subprocess.run(["git", "-C", str(tree), "rev-parse", "--is-inside-work-tree"],
                               capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return "could not run git to check for tracked files"
    if probe.returncode != 0:
        if "not a git repository" in probe.stderr:
            return None
        return "git could not say whether files here are tracked"
    if probe.stdout.strip() != "true":
        return None
    try:
        files = subprocess.run(["git", "-C", str(tree), "ls-files", "-z", "--", "."],
                               capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return "could not list tracked files"
    if files.returncode != 0:
        return "could not list tracked files"
    first = next((f for f in files.stdout.split(b"\0") if f), None)
    return f"git tracks files inside, e.g. {os.fsdecode(first)}" if first else None


def find_derived_orphans(size_live: bool = True):
    """Split DerivedData into live, orphaned, offline, and unknown.

    `offline` is a third bucket rather than a flavour of orphan because the two need opposite
    handling: an orphan's project path is gone for good, while an offline one belongs to a
    project that still exists on an unmounted volume. It is reported and never deleted, the
    same treatment the `unknown` IDE bucket gets, since re-running once the volume is back
    reclassifies it correctly at no cost. A project path that exists but cannot be stat'ed
    (permissions, privacy controls) goes there too, with its own reason.

    `unknown` holds entries with no readable WorkspacePath. Nothing ties them to a project,
    and age is not evidence of death (an idle project's cache is old too), so they are
    reported for a human and never deleted.

    `size_live=False` skips `du` on entries that are staying put. Their size is only ever
    printed in the report, and sizing a couple of multi-GB trees dominates the runtime of an
    --apply run that is about to delete something else entirely.
    """
    live, orphan, offline, unknown = [], [], [], []
    if not DERIVED.is_dir():
        return live, orphan, offline, unknown
    for d in sorted(DERIVED.iterdir()):
        if not d.is_dir() or d.name.endswith(".noindex"):
            continue
        workspace = None
        info = d / "info.plist"
        try:
            with open(info, "rb") as fh:
                workspace = plistlib.load(fh).get("WorkspacePath")
        except Exception:
            workspace = None
        if not isinstance(workspace, str) or not os.path.isabs(workspace):
            unknown.append({"path": str(d), "workspace": None,
                            "mb": mb(d) if size_live else None,
                            "reason": "no readable WorkspacePath in info.plist"})
            continue
        state = project_state(workspace)
        if state == "live":
            live.append({"path": str(d), "workspace": workspace, "mb": mb(d) if size_live else None})
        elif state == "gone":
            orphan.append({"path": str(d), "workspace": workspace, "mb": mb(d),
                           "reason": "project path no longer exists"})
        else:
            offline.append({"path": str(d), "workspace": workspace,
                            "mb": mb(d) if size_live else None,
                            "reason": {
                                "unreadable": "project path not readable",
                                "generated": "project folder exists, workspace file missing "
                                             "(may be generated)",
                            }.get(state, "project volume is not mounted")})
    return live, orphan, offline, unknown


def find_inrepo_builds():
    """`xcodebuild -derivedDataPath build` writes a full second copy inside the checkout.
    Signature: <checkout>/build/Build/Products, and nothing at the top of `build/` beyond
    DERIVED_DATA_CHILDREN. A `build/` that also holds other files is skipped, because
    `Build/Products` alone does not prove the whole directory is regenerable output."""
    found, skipped = [], []
    busy = xcodebuild_running()
    seen = set()
    scanned = set()
    for root in SEARCH_ROOTS:
        if not root.is_dir():
            continue
        try:
            st = root.stat()
        except OSError:
            continue
        # Dedupe by inode rather than path string. On a case-insensitive volume ~/code and
        # ~/Code are one directory, and realpath does not normalize the casing, so a string
        # compare would run the same multi-second `find` twice. Also covers symlinked roots.
        if (st.st_dev, st.st_ino) in scanned:
            continue
        scanned.add((st.st_dev, st.st_ino))
        # NUL-separated: a newline in a directory name would otherwise split one path into
        # two, and the leading fragment's grandparent can be a directory far above any build
        # tree.
        out = subprocess.run(
            ["find", str(root), "-maxdepth", "9", "-type", "d",
             "-path", "*/build/Build/Products", "-prune", "-print0"],
            capture_output=True)
        for raw in out.stdout.split(b"\0"):
            if not raw:
                continue
            line = os.fsdecode(raw)
            if not line.endswith("/build/Build/Products"):
                continue
            tree = Path(line).parent.parent
            if tree.name != "build" or tree.is_symlink() or root not in tree.parents:
                continue
            if str(tree) in seen:
                continue
            seen.add(str(tree))
            try:
                foreign = sorted(c.name for c in tree.iterdir()
                                 if c.name not in DERIVED_DATA_CHILDREN)
            except OSError:
                foreign = ["(unreadable)"]
            tracked = None if foreign else git_tracked_under(tree)
            if foreign:
                skipped.append({"path": str(tree),
                                "reason": f"holds non-Xcode files, e.g. {foreign[0]}"})
            elif tracked:
                skipped.append({"path": str(tree), "reason": tracked})
            elif busy:
                skipped.append({"path": str(tree), "reason": "xcodebuild is running"})
            elif recently_touched(tree, MIN_AGE_DAYS):
                skipped.append({"path": str(tree), "reason": f"modified within {MIN_AGE_DAYS}d"})
            else:
                found.append({"path": str(tree), "mb": mb(tree)})
    return found, skipped


def version_key(v: str) -> tuple:
    """Numeric tuple for a version string, so comparisons are ordinal rather than textual.

    String comparison silently breaks at digit-width boundaries: `"2024.9" > "2024.10"`
    lexicographically, and `"2024.10".startswith("2024.1")` is True. Both mistakes point
    the same way for this tool, at misclassifying a LIVE IDE cache root as stale, and those
    roots hold user settings.
    """
    return tuple(int(p) if p.isdigit() else 0 for p in re.split(r"[.\-]", v)[:4])


def same_series(installed: str, series: str) -> bool:
    """Whether an installed version belongs to a cache root's version series.

    Compares the leading components numerically instead of `startswith`, which cannot tell
    series 2024.1 from 2024.10.
    """
    want = version_key(series)
    got = version_key(installed)
    return got[:len(want)] == want


def installed_ide_versions() -> dict:
    """Every marketing version of each installed IDE, from every location in APP_SCAN_ROOTS.

    All versions are kept, not just the highest: someone with two copies of one IDE
    installed side by side uses both, and keeping only the newest would make the older
    copy's cache roots look like an upgrade left them behind.

    Scan breadth is a safety property, not a nicety. A missed install makes that IDE's cache
    roots look unreferenced, and those roots include settings, so the cost of scanning too
    narrowly is deleting a live IDE's configuration. Hence `~/Applications` and one level
    deeper in both Applications roots, plus the JetBrains Toolbox root, which Toolbox manages
    itself and which needs no `~/Applications` shortcut to exist.

    Detection can still be incomplete for an install location nobody anticipated, so this is
    only the first of two guards: `apply` additionally refuses to delete a settings-holding
    root without the explicit `ide-settings` category.

    Also returns every `dataDirectoryName` from the bundles' `product-info.json` (the exact
    cache and settings folder name the IDE uses, the strongest liveness evidence there is),
    and the app names whose version could not be read as `YYYY.N` with no
    `product-info.json` to fall back on. EAP builds report versions like
    `EAP IU-253.17525.95`, which no version comparison can place, so their product's roots
    are never called stale.
    """
    versions, data_dirs, opaque = {}, set(), set()
    for root, patterns in APP_SCAN_ROOTS:
        if not root.is_dir():
            continue
        for pattern in patterns:
            for app in root.glob(pattern):
                info = app / "Contents/Info.plist"
                if not info.is_file():
                    continue
                data_dir = None
                try:
                    with open(app / "Contents/Resources/product-info.json", "rb") as fh:
                        data_dir = json.load(fh).get("dataDirectoryName")
                except Exception:
                    data_dir = None
                if isinstance(data_dir, str) and data_dir:
                    data_dirs.add(data_dir)
                    # The folder name carries the version series, which is what an EAP's
                    # marketing version hides, so it also counts as an installed version.
                    dm = re.search(r"(\d{4}\.\d+)$", data_dir)
                    if dm:
                        versions.setdefault(app.stem, set()).add(dm.group(1))
                else:
                    data_dir = None
                try:
                    with open(info, "rb") as fh:
                        v = plistlib.load(fh).get("CFBundleShortVersionString")
                except Exception:
                    v = None
                if v:
                    versions.setdefault(app.stem, set()).add(str(v))
                if not data_dir and not re.match(r"\d{4}\.\d+", str(v or "")):
                    opaque.add(app.stem)
    return ({name: sorted(vs, key=version_key) for name, vs in versions.items()},
            data_dirs, opaque)


def find_ide_version_caches():
    """Classify per-version IDE cache roots, fail-safe by design.

    These roots are not all regenerable: the Application Support ones hold user SETTINGS
    (keymaps, code styles, plugin state), so deleting one that belongs to a LIVE IDE loses
    configuration rather than just costing a re-index. "Stale" therefore requires positive
    evidence that an upgrade happened, not merely the absence of a match:

      live     an installed IDE reports this exact version series
      stale    that product IS installed at a DIFFERENT version, which proves an upgrade
      unknown  the product was not detected at all. It may be uninstalled, or installed
               somewhere not scanned. Reported for the human, never deleted by --apply.

    `stale` is evidence of an upgrade, but that evidence is only as good as the install scan:
    an IDE detected at an old version in one location while its current version sits in a
    location APP_SCAN_ROOTS misses looks like an upgrade that never happened, and the "old"
    root being condemned is the live one. `apply` therefore treats `holds_settings` as a
    second gate rather than relying on detection alone.
    """
    installed, data_dirs, opaque = installed_ide_versions()
    live, stale, unknown = [], [], []
    roots = [HOME / "Library/Caches/Google", HOME / "Library/Caches/JetBrains",
             HOME / "Library/Application Support/Google",
             HOME / "Library/Application Support/JetBrains"]
    for root in roots:
        if not root.is_dir():
            continue
        for d in sorted(root.iterdir()):
            m = re.match(r"([A-Za-z]+?)(\d{4}\.\d+(?:\.\d+)?)$", d.name)
            if not m:
                continue
            product, version = m.groups()
            if d.is_symlink():
                # Never followed: deleting through it would delete whatever it points at.
                unknown.append({"path": str(d), "product": product, "version": version,
                                "mb": 0, "holds_settings": "Application Support" in str(d),
                                "keep": [], "evidence": "symlink, not followed"})
                continue
            if not d.is_dir():
                continue
            series = ".".join(version.split(".")[:2])
            key = product.lower().replace("ce", "")
            matching = [name for name in set(installed) | opaque
                        if key and key in name.lower().replace(" ", "")]
            same_product = sorted({iv for name in matching for iv in installed.get(name, ())
                                   if re.match(r"\d{4}\.\d+", iv)}, key=version_key)
            opaque_match = sorted(name for name in matching if name in opaque)
            keep = [c for c in PRESERVED_IDE_CHILDREN if (d / c).is_dir()]
            size = mb(d) - sum(mb(d / c) for c in keep)
            rec = {"path": str(d), "product": product, "version": version, "mb": size,
                   "holds_settings": "Application Support" in str(d), "keep": keep}
            if d.name in data_dirs or any(same_series(iv, series) for iv in same_product):
                live.append(rec)
            elif opaque_match:
                rec["evidence"] = (f"{', '.join(opaque_match)} installed with a version that "
                                   "cannot be compared (e.g. an EAP build)")
                unknown.append(rec)
            elif same_product:
                rec["evidence"] = f"{product} installed at {', '.join(same_product)}"
                stale.append(rec)
            else:
                rec["evidence"] = (f"no {product} found in /Applications, ~/Applications, "
                                   "or the JetBrains Toolbox root")
                unknown.append(rec)
    return live, stale, unknown, installed


def find_orphaned_sims():
    """Simulators whose runtime is no longer installed; they can never boot again.

    Deliberately narrower than `simctl delete unavailable`, which also removes devices that
    are unavailable for other reasons (a device type this Xcode dropped, a runtime on a disk
    image that is not mounted). A device qualifies only when simctl reports it unavailable
    AND its runtime identifier is absent from `simctl list runtimes`. Saying that needs both
    inventories, so if either query fails this returns None and nothing is deleted. simctl
    can hang when CoreSimulator is wedged, hence the timeouts.
    """
    def query(kind):
        out = subprocess.run(["xcrun", "simctl", "list", kind, "-j"],
                             capture_output=True, text=True, timeout=60)
        if out.returncode != 0:
            raise ValueError(f"simctl list {kind} failed")
        return json.loads(out.stdout)

    try:
        runtimes = query("runtimes").get("runtimes")
        devices = query("devices").get("devices")
        if not isinstance(runtimes, list) or not isinstance(devices, dict):
            return None
        installed = {r.get("identifier") for r in runtimes if isinstance(r, dict)}
    except (subprocess.TimeoutExpired, OSError, ValueError, AttributeError):
        return None
    return [{"udid": d["udid"], "name": d.get("name", "?"), "runtime": runtime}
            for runtime, devs in devices.items() if runtime not in installed
            for d in (devs if isinstance(devs, list) else [])
            if isinstance(d, dict) and d.get("udid") and d.get("isAvailable") is False]


def gather(only=None):
    """Collect state. `only` is the set of categories about to be acted on; anything no
    category needs is skipped.

    This matters because the scans are wildly uneven: detecting orphaned DerivedData is a
    handful of plist reads, while `find_inrepo_builds` walks every checkout under the
    search roots. Gathering everything to delete one orphan measured 93 seconds against
    0.05 for the part that was actually needed, which is the difference between a scheduled
    or scripted sweep that finishes in a blink and one that stalls the machine.
    """
    def want(*cats):
        return only is None or any(c in only for c in cats)

    full = only is None
    live_dd, orphan_dd, offline_dd, unknown_dd = (find_derived_orphans(size_live=full)
                                                  if want("derived-orphans")
                                                  else ([], [], [], []))
    inrepo, inrepo_skipped = find_inrepo_builds() if want("inrepo-builds") else ([], [])
    live_ide, stale_ide, unknown_ide, installed = (
        find_ide_version_caches() if want("ide-versions", "ide-settings") else ([], [], [], {}))
    sims = find_orphaned_sims() if want("sims") else None
    return {
        "derived_live": live_dd,
        "derived_orphans": orphan_dd,
        "derived_offline": offline_dd,
        "derived_unknown": unknown_dd,
        "inrepo_builds": inrepo,
        "inrepo_skipped": inrepo_skipped,
        "ide_live": live_ide,
        "ide_stale": stale_ide,
        "ide_unknown": unknown_ide,
        "installed_ides": installed,
        "orphaned_sims": sims,
        "totals": {
            "derived_orphans_mb": sum(r["mb"] for r in orphan_dd),
            "inrepo_builds_mb": sum(r["mb"] for r in inrepo),
            # Split because `ide-versions` frees only the first of these. The settings-holding
            # roots need the explicit `ide-settings` category, so folding them into one number
            # would promise space the default categories do not free.
            "ide_stale_mb": sum(r["mb"] for r in stale_ide if not r.get("holds_settings")),
            "ide_settings_mb": sum(r["mb"] for r in stale_ide if r.get("holds_settings")),
            # Reported but NOT reclaimable: --apply never touches the unknown bucket.
            "ide_unknown_mb": sum(r["mb"] for r in unknown_ide),
            # Precomputed so every consumer (report, --json) agrees on what "reclaimable"
            # means, instead of each one re-deriving it and risking the same drift.
            "reclaimable_mb": sum(r["mb"] for r in orphan_dd)
                              + sum(r["mb"] for r in inrepo)
                              + sum(r["mb"] for r in stale_ide
                                    if not r.get("holds_settings")),
        },
    }


def report(data):
    t = data["totals"]
    print("PATH-KEYED  Xcode DerivedData")
    print("  Orphaned because the project path is gone. `git worktree prune` cannot")
    print("  reclaim these; nothing can, until something deletes them explicitly.")
    if data["derived_orphans"]:
        for r in data["derived_orphans"]:
            print(f"    ORPHAN {r['mb']:>6} MB  {Path(r['path']).name}")
            print(f"             <- {short(r['workspace']) if r['workspace'] else r['reason']}")
    else:
        print("    (no orphans)")
    for r in data.get("derived_offline", []):
        size = f"{r['mb']:>6} MB" if r.get("mb") is not None else "     ? MB"
        print(f"    offline {size}  {Path(r['path']).name}")
        print(f"             <- {short(r['workspace'])}")
        print(f"             {r['reason']}, so the project may still exist; NOT deleted")
    for r in data.get("derived_unknown", []):
        size = f"{r['mb']:>6} MB" if r.get("mb") is not None else "     ? MB"
        print(f"    ?      {size}  {Path(r['path']).name}")
        print(f"             {r['reason']}; NOT deleted, decide by hand")
    for r in data["derived_live"]:
        print(f"    live   {r['mb']:>6} MB  {Path(r['path']).name}")

    print("\nPATH-KEYED  duplicate in-repo build trees")
    print("  `-derivedDataPath build` keeps a second full copy inside the checkout.")
    for r in data["inrepo_builds"]:
        print(f"    DUPE   {r['mb']:>6} MB  {short(r['path'])}")
    for r in data["inrepo_skipped"]:
        print(f"    skip           {short(r['path'])}  ({r['reason']})")
    if not data["inrepo_builds"] and not data["inrepo_skipped"]:
        print("    (none found)")

    print("\nVERSION-KEYED  IDE cache roots left behind by upgrades")
    for r in data["ide_stale"]:
        flag = " [holds settings]" if r.get("holds_settings") else ""
        print(f"    STALE  {r['mb']:>6} MB  {r['product']} {r['version']}{flag}  ({short(Path(r['path']).parent)})")
        print(f"             {r.get('evidence', '')}")
        if r.get("keep"):
            print(f"             keeps {', '.join(r['keep'])} (edit history, not regenerable)")
        if r.get("holds_settings"):
            print("             holds settings; needs the 'ide-settings' category, not 'all'")
    for r in data.get("ide_unknown", []):
        flag = " [holds settings]" if r.get("holds_settings") else ""
        print(f"    ?      {r['mb']:>6} MB  {r['product']} {r['version']}{flag}  ({short(Path(r['path']).parent)})")
        print(f"             {r.get('evidence', '')}; NOT deleted, decide by hand")
    for r in data["ide_live"]:
        print(f"    live   {r['mb']:>6} MB  {r['product']} {r['version']}")
    if data["installed_ides"]:
        ides = ", ".join(f"{k} {'/'.join(v)}" for k, v in sorted(data["installed_ides"].items())
                         if any(x in k for x in ("Studio", "Charm", "IDEA", "Xcode")))
        print(f"    installed: {ides or '(none detected)'}")

    sims = data["orphaned_sims"]
    if sims is None:
        print("\nSimulators: could not query simctl (timed out or failed), count unknown")
    elif sims:
        print(f"\nSimulators whose runtime is uninstalled: {len(sims)}"
              " (reclaim with the opt-in 'sims' category; not part of 'all')")

    print("\nNOT TOUCHED, and why")
    for name in PROTECTED:
        p = HOME / "Library/Developer/Xcode" / name
        if p.is_dir():
            why = ("dSYMs for shipped builds; deleting loses release symbolication"
                   if name == "Archives" else "re-downloaded only when that device+OS reconnects")
            print(f"    {mb(p):>6} MB  {name}  ({why})")
    for rel, why in SHARED_STORES:
        p = Path(rel.replace("~", str(HOME)))
        if p.is_dir():
            print(f"    {mb(p):>6} MB  {rel}  ({why})")

    print("\nRECLAIMABLE")
    print(f"    path-keyed orphans:      {t['derived_orphans_mb']:>7} MB")
    print(f"    duplicate in-repo trees: {t['inrepo_builds_mb']:>7} MB")
    print(f"    stale IDE version roots: {t['ide_stale_mb']:>7} MB")
    # Sum the named categories explicitly rather than sum(t.values()): `ide_unknown_mb` and
    # `ide_settings_mb` also live in totals, and the default categories never delete either,
    # so folding them in would promise space the tool will not free and leave the itemized
    # lines not adding up.
    print(f"    combined:                {t['reclaimable_mb']:>7} MB")
    if t.get("ide_settings_mb"):
        print(f"\n    ({t['ide_settings_mb']} MB of stale IDE roots holding settings excluded "
              "above; pass 'ide-settings' to include them)")
    if t["ide_unknown_mb"]:
        print(f"\n    ({t['ide_unknown_mb']} MB of unidentified IDE roots excluded above; "
              "decide those by hand)")


def apply(data, categories):
    """Delete the chosen categories. Returns (freed_mb, failures); only entries that are
    verifiably gone count toward freed_mb."""
    freed = 0
    failures = 0

    def drop(r, label, keep=()):
        nonlocal freed, failures
        if remove(r["path"], keep=keep):
            freed += r["mb"]
            note = f"  (kept {', '.join(keep)})" if keep else ""
            print(f"removed {r['mb']:>6} MB  {label}{note}")
        else:
            failures += 1
            print(f"FAILED           {label}  (not fully deleted: permissions, or it changed "
                  "since the scan)")

    if "derived-orphans" in categories:
        for r in data["derived_orphans"]:
            drop(r, Path(r["path"]).name)
    if "inrepo-builds" in categories:
        for r in data["inrepo_builds"]:
            drop(r, short(r["path"]))
    if "ide-versions" in categories or "ide-settings" in categories:
        # Only the `stale` bucket, never `unknown`: an undetected product may simply be
        # installed somewhere this script does not scan.
        for r in data["ide_stale"]:
            # Within `stale`, an Application Support root holds live IDE settings and is the
            # only non-regenerable thing this tool can delete, while "stale" itself rests on
            # an install scan that a location APP_SCAN_ROOTS misses can defeat. Widening that
            # scan closes known gaps one at a time; requiring the category closes the class,
            # so these need naming explicitly and never ride along with `all`. The two
            # categories gate their own roots independently, so naming one never deletes
            # what only the other covers.
            if r.get("holds_settings"):
                if "ide-settings" not in categories:
                    print(f"kept    {r['mb']:>6} MB  {r['product']} {r['version']}"
                          "  (holds settings; pass ide-settings to remove)")
                    continue
            elif "ide-versions" not in categories:
                continue
            drop(r, f"{r['product']} {r['version']}", keep=tuple(r.get("keep") or ()))
    if "sims" in categories:
        sims = data.get("orphaned_sims")
        if sims is None:
            failures += 1
            print("FAILED           simulators: inventory query failed, nothing deleted")
        for d in sims or []:
            try:
                r = subprocess.run(["xcrun", "simctl", "delete", d["udid"]],
                                   capture_output=True, text=True, timeout=120)
                ok = r.returncode == 0
            except (subprocess.TimeoutExpired, OSError):
                ok = False
            if ok:
                print(f"removed simulator {d['name']} ({d['udid']})")
            else:
                failures += 1
                print(f"FAILED           simulator {d['name']} ({d['udid']})")
    avail = subprocess.run(["df", "-m", "/"], capture_output=True, text=True).stdout.splitlines()
    free_mb = avail[1].split()[3] if len(avail) > 1 else "?"
    print(f"\nreclaimed {freed} MB. free now: {free_mb} MB")
    if failures:
        print(f"{failures} deletion(s) failed; see FAILED lines above", file=sys.stderr)
    return freed, failures


CATEGORIES = ["derived-orphans", "inrepo-builds", "ide-versions"]
# Valid to pass, deliberately excluded from `all`. This one deletes IDE roots that hold live
# settings, the only non-regenerable target here, on the strength of an install scan that can
# be incomplete. `all` is what someone types when they want space back without reading the
# report, which is exactly when they should not be risking their keymaps.
# `sims` acts on a different subsystem through a different tool, so it is named on purpose
# rather than swept up by `all`.
OPT_IN_CATEGORIES = ["ide-settings", "sims"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    ap.add_argument("--apply", nargs="+", metavar="CATEGORY", default=None,
                    help=f"delete these categories: {' '.join(CATEGORIES)} (or 'all'); "
                         f"opt-in only: {' '.join(OPT_IN_CATEGORIES)}")
    args = ap.parse_args()

    if args.apply:
        # Validate what was actually typed, not the expansion of it, and do it before scanning
        # so a typo costs nothing instead of a full sweep. Checking the expansion would let
        # `--apply all bogus` through, because `all` replaces the whole list and the typo
        # disappears before anything looks at it.
        bad = [c for c in args.apply if c not in CATEGORIES + OPT_IN_CATEGORIES + ["all"]]
        if bad:
            print(f"unknown categor{'y' if len(bad) == 1 else 'ies'}: {', '.join(bad)}", file=sys.stderr)
            print(f"valid: {', '.join(CATEGORIES + OPT_IN_CATEGORIES)}, all", file=sys.stderr)
            return 2
        if "all" in args.apply:
            # `all` covers the default categories, but keep any opt-in named alongside it:
            # replacing the list wholesale would drop `ide-settings` and then print a `kept`
            # line telling someone to pass the flag they just passed.
            cats = CATEGORIES + [c for c in OPT_IN_CATEGORIES if c in args.apply]
        else:
            cats = args.apply
        _, failures = apply(gather(set(cats)), cats)
        return 1 if failures else 0

    data = gather()
    if args.json:
        print(json.dumps(data, indent=2))
    else:
        report(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
