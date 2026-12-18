"""List generated files still tracked by Git. Read-only, even with --null.

Run from repository root. Use --list to review every candidate. Only --null
writes NUL-delimited literal paths to stdout for git rm --cached. Never
pipe to a working-tree deletion command. Back up data on OTHER clones before
pulling a commit that untracks it: Git can remove clean copies there.
"""
from pathlib import Path
import argparse
import subprocess
import sys


def git(*args):
    return subprocess.check_output(['git', *args])


def generated(path):
    if path.endswith(('.pyc', '.log', '.log.gz')) or '/__pycache__/' in path:
        return True
    if path.startswith('models/'):
        return path.endswith('.pkl')
    if path.startswith('logs/'):
        return path.endswith(('.txt', '/.current_ts'))
    if not path.startswith('outputs/') or path.startswith(('outputs/misc/bb/', 'outputs/dj/')):
        return False
    return path.endswith(('.csv', '.csv.gz', '.png', '.parquet', '.json', '.lock',
                          '.bak', '.bak2', '/ball_last_posted.txt'))


def main():
    opts = argparse.ArgumentParser(description=__doc__)
    mode = opts.add_mutually_exclusive_group()
    mode.add_argument('--list', action='store_true')
    mode.add_argument('--null', action='store_true')
    args = opts.parse_args()
    if Path.cwd().resolve() != Path(__file__).resolve().parents[1]:
        opts.error('run from repository root')
    tracked = git('ls-files', '-ci', '--exclude-from=.gitignore', '-z').split(b'\0')
    candidates = [p for p in tracked if generated(p.decode(errors='surrogateescape'))]
    if args.null:
        if git('diff', '--cached', '--name-only', '-z'):
            opts.error('index already has staged changes; review them first')
        if not candidates or not all(Path(p.decode(errors='surrogateescape')).is_file() for p in candidates):
            opts.error('no candidates or missing local file; review --list')
        sys.stdout.buffer.write(b''.join(p + b'\0' for p in candidates))
    elif args.list:
        for path in candidates:
            print(path.decode(errors='surrogateescape'))
    else:
        paths = set(candidates)
        total = removed = 0
        for record in git('ls-tree', '-r', '-l', '-z', 'HEAD').split(b'\0'):
            if record:
                info, path = record.split(b'\t', 1)
                if info.split()[1] == b'blob':
                    size = int(info.split()[-1])
                    total += size
                    if path in paths:
                        removed += size
        print(f'{len(paths)} candidates. HEAD file sizes: {total / 2**20:.1f} MiB; '
              f'excluded: {removed / 2**20:.1f} MiB; remaining: {(total-removed) / 2**20:.1f} MiB.')
        print('Uncompressed snapshot only, not historical Git objects or network transfer.')


if __name__ == '__main__':
    main()
