# Keep generated data on the Pi, not in future pushes

`.gitignore` only affects untracked files. `tracked_runtime.py` prints a
reviewable subset of tracked files matching this repo's ignore file. It does
not modify the index or delete data. Existing history is not cleaned by a
later deletion commit.

Before starting, back up irreplaceable datasets and model weights separately.
A fresh clone will need its own restored data. **Back up the Mac clone too**
before pulling the change: a pull can delete previously tracked files there.
Never use `git clean -x` on a data-bearing checkout.

## Review first

```sh
cd ~/discordBot
git fetch origin
git status -sb
git log --oneline origin/main..HEAD
git diff --cached --stat
python3 scripts/tracked_runtime.py
python3 scripts/tracked_runtime.py --list | less
```

If `f168ef8` is **still HEAD, is the only unpublished commit, its parent is
origin/main, and nothing else is staged**, use the following to exclude the
runtime blobs from that very commit. Stop if the branch has changed or is
shared. Do not amend a published commit.

```sh
git branch backup/before-runtime-cleanup HEAD
python3 scripts/tracked_runtime.py --null | git --literal-pathspecs rm --cached --quiet --pathspec-from-file=- --pathspec-file-nul
```

`--cached` is required. These are staged deletions from the repository only.
Check `git diff --cached --name-status` and verify files are still present.
Stage `.gitignore`, this helper, and whichever code/tests you want to include
**yourself**, then inspect `git diff --cached origin/main --stat`. Amend the
unpublished commit with `git commit --amend --no-edit`. Push just `main`,
not `--all` (the local backup contains the large commit). No force push is
needed if the remote is still at the parent. If the large commit is already
published, use an ordinary new commit instead; it prevents future churn but
will not shrink history. This does not reclaim space on the Pi.
