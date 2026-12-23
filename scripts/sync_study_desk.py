"""Adopt the GitHub Study Desk branch after the original Windows bundle and patches.

Run at the repo root after fetching origin. Only known, complete snapshots may
be adopted. No reset, stash, clean, force checkout, or new commit is necessary.
"""

import os
import subprocess
import tempfile
from pathlib import Path

BRANCH = "phase2/study-desk-quality"
REMOTE = "origin/" + BRANCH
BACKUP = "phase2/study-desk-before-sync"
BUNDLE = "10b6f79036f753fce5f91d3db4ba14e48bb28120"
SNAPSHOT = "95740fc11dcefd47f4df981b5f50bca7ead0f436"
TREE = "211c542399c9cd4c9f867dcd8721fdd36aec215b"


def git(*args, index=None):
    env = os.environ.copy()
    if index is not None:
        env["GIT_INDEX_FILE"] = str(index)
    return subprocess.check_output(["git", *args], env=env, text=True).strip()


def require(condition, message):
    if not condition:
        raise SystemExit("Stopped. " + message)


def main():
    require(not os.environ.get("GIT_INDEX_FILE"), "Use the normal Git index.")
    require(not git("rev-parse", "--show-prefix"), "Run from the AURA root.")
    require(git("branch", "--show-current") == BRANCH, "Expected branch " + BRANCH)
    for marker in (
        "MERGE_HEAD",
        "CHERRY_PICK_HEAD",
        "REVERT_HEAD",
        "rebase-apply",
        "rebase-merge",
    ):
        require(
            not Path(git("rev-parse", "--git-path", marker)).exists(),
            "Finish the current Git operation first.",
        )
    tip = git("rev-parse", "--verify", "refs/remotes/" + REMOTE)
    head = git("rev-parse", "HEAD")
    require(git("merge-base", SNAPSHOT, tip) == SNAPSHOT, "Unexpected remote history.")
    require(git("rev-parse", SNAPSHOT + "^{tree}") == TREE, "Unexpected snapshot.")
    if head == tip:
        print("Already on the fetched Study Desk version. Local edits were left alone.")
        return
    if git("merge-base", head, tip) == head:
        require(
            not git("diff", "--name-only", "--cached"), "The index has staged changes."
        )
        # Accept unrelated benchmark edits. Explicitly protect ignored files,
        # including any local file where the incoming branch adds a path.
        incoming = git("diff", "--no-renames", "--name-only", head, tip).splitlines()
        if incoming:
            edited = git("diff", "--name-only", "--", *incoming)
            untracked = git("ls-files", "--others", "--", *incoming)
            conflicts = "\n".join(name for name in (edited, untracked) if name)
            require(not conflicts, "Local files overlap incoming changes:\n" + conflicts)
        git("merge", "--ff-only", "--no-overwrite-ignore", tip)
    else:
        require(
            head == BUNDLE, "Unrecognized local commits. Your branch was left alone."
        )
        require(
            not git("diff", "--name-only", "--cached"), "The index has staged changes."
        )
        require(
            not git("branch", "--list", BACKUP), "The backup branch already exists."
        )
        paths = git("diff", "--name-only", BUNDLE, SNAPSHOT).splitlines()
        # Only stage the bundle-to-snapshot paths. The temporary index starts
        # at the bundle, so unrelated working-tree edits never enter its tree.
        with tempfile.TemporaryDirectory() as folder:
            index = Path(folder) / "index"
            git("read-tree", head, index=index)
            git("add", "--", *paths, index=index)
            if git("write-tree", index=index) != TREE:
                changed = git("diff", "--cached", "--name-only", SNAPSHOT, index=index)
                raise SystemExit(
                    "Stopped. Files differ from the warmup snapshot:\n" + changed
                )

            # Git will carry unrelated edits across both switches. Check for
            # collisions with later commits before changing the real index.
            incoming = git(
                "diff", "--no-renames", "--name-only", SNAPSHOT, tip
            ).splitlines()
            if incoming:
                edited = git("diff", "--name-only", "--", *incoming, index=index)
                untracked = git("ls-files", "--others", "--", *incoming, index=index)
                conflicts = "\n".join(name for name in (edited, untracked) if name)
                require(
                    not conflicts, "Local files overlap incoming changes:\n" + conflicts
                )

        require(git("rev-parse", "HEAD") == head, "Branch moved during verification.")
        git("add", "--", *paths)
        require(
            git("write-tree") == TREE,
            "Files changed during verification. Review git status.",
        )
        git("switch", "--detach", "--no-overwrite-ignore", SNAPSHOT)
        git("branch", "-m", BRANCH, BACKUP)
        git("switch", "--no-overwrite-ignore", "-c", BRANCH, tip)
        print("Previous local branch retained as " + BACKUP)
    git("branch", "--set-upstream-to=" + REMOTE, BRANCH)
    print("Study Desk is synced at " + git("rev-parse", "--short", "HEAD"))
    print("Use git pull --ff-only for future updates.")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as error:
        raise SystemExit("Git stopped. Check git status before continuing.") from error
