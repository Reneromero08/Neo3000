#!/usr/bin/env python3
"""Local tripwire at the mandatory CatCAS design-commit boundary.

The 182–184 interface is exhausted. There is deliberately no free-form
"approved" field. A different mechanism needs a new, tested admission rule
before its first draw. See lab/ARCHITECTURE_REVIEW.md. This is a workflow
check, not access control. Use only the effective Git index, never import
or execute a proposed experiment.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys


CLOSED = (
    "CatCAS blind design stopped before commitment. The host-directed relay "
    "already passes dependence without a neural recipient. Keep the proposal "
    "on public/spent inputs. See lab/ARCHITECTURE_REVIEW.md for the "
    "mechanism-specific exit test."
)


def git(*args):
    return subprocess.check_output(['git', *args])


def reserved(path):
    if not path.casefold().startswith("lab/"):
        return False
    name = Path(path.casefold()).name
    return name.startswith(('neo-infinity-neutral-', 'neo-infinity-cal-',
                            'neo-infinity-swap-', 'neo-infinity-relay-')) and name.endswith(
        ('-design.json', '-late.json'))


def looks_like_draw(data):
    """Catch a renamed 182–184 commitment without reserving unrelated JSON."""
    try:
        row = json.loads(data)
    except (ValueError, RecursionError):
        return False
    if not isinstance(row, dict):
        return False

    def digest(k, length):
        v = row.get(k)
        return (isinstance(v, str) and len(v) == length and
                not set(v.lower()) - set('0123456789abcdef'))

    return digest('key', 64) and (
        (digest('code', 40) and (digest('blind', 64) or digest('packet', 64))) or
        (digest('forecasts', 40) and (digest('relay', 64) or digest('packet', 64))))


def blocked_paths():
    changed = git('diff', '--cached', '--no-ext-diff', '--name-only',
                  '--no-renames', '--diff-filter=ACDMT', '-z', '--')
    for raw in changed.split(b'\0'):
        if not raw:
            continue
        path = os.fsdecode(raw)
        if reserved(path):
            yield path
        elif (path.casefold().startswith('lab/') and
              Path(path.casefold()).name.startswith('neo-') and
              path.casefold().endswith('.json')):
            # No inference from arbitrary non-NEO data. Reserved names
            # above are protected on deletion and regardless of size.
            obj = ':' + path
            if git('ls-files', '--stage', '-z', '--', ':(literal)'+path):
                if int(git('cat-file', '-s', obj)) <= 65536 and looks_like_draw(git('cat-file', 'blob', obj)):
                    yield path


STOP = '- [ ] STOP / CAT_CHAT / no automatic successor'
PRIOR = '064dc9a01e4188a6fb6e958d5164f514e288a599e5a776157ecf7702ae1e368f'
LOOP = '- [ ] CAT_CHAT / OP189 / two full Qwen passes in V16 / placement only'
LOOP_DIR = 'tools/qwen35-small-probe/qtape/holo/loop/'


def loop_contract(c):
    return (isinstance(c,dict) and c.get('stage')=='OP189' and
            c.get('claim')=='placement-only' and c.get('mode') in ('bringup','qualify') and
            c.get('passes')==2 and c.get('layers')==24 and
            isinstance(c.get('sources'),dict) and isinstance(c.get('binaries'),dict) and
            set(c['binaries'])=={'guest','native','scalar'})


def mission_violation(path, data):
    """Closed queue. Inspect staged bytes only. Never run proposed code."""
    p = path.casefold()
    if p == 'tasks.md':
        first = re.search(rb'^\s*[-*+]\s+\[ \].*$', data, re.M)
        return not first or first.group().strip() not in (STOP.encode(),LOOP.encode())
    if p == 'lab/mission.json':
        try:
            c=json.loads(data)
            return not (loop_contract(c) or any(c==dict(stage=s,mode='closed',claim='placement-only')
                                              for s in ('OP188','OP189')))
        except (ValueError, RecursionError):
            return True
    if p.startswith('lab/neo-') and p.endswith(('-design.json','-late.json','-commission.json')):
        return True
    if p.startswith('tools/qwen35-small-probe/qtape/') and p.endswith(('.py','.sh','.c','.cpp','.h')):
        return any(marker in data for marker in (b'v11_register_payload_module(', b'catcas-ts',
                    b'neo-catcas-', b'.Rig()', b"vm['process']", b'vm["process"]'))
    return False


def mission_blocks():
    changed = git('diff','--cached','--no-ext-diff','--name-only','--no-renames','-z','--')
    for raw in changed.split(b'\0'):
        if not raw:
            continue
        path = os.fsdecode(raw)
        if not path.casefold().startswith(('tasks.md','lab/mission.json','lab/neo-',
                                           'tools/qwen35-small-probe/qtape/')):
            continue
        if not git('ls-files','--stage','-z','--',':(literal)'+path):
            if path in ('TASKS.md','lab/mission.json'):
                yield path
            continue
        if path.casefold().endswith(('.md','.json','.py','.sh','.c','.cpp','.h')):
            data=git('cat-file','blob',':'+path)
            if path in (LOOP_DIR+'guest.c',LOOP_DIR+'catcas.py'):
                c=json.loads(git('cat-file','blob',':lab/mission.json'))
                if (loop_contract(c) and c['sources'].get(path)==hashlib.sha256(data).hexdigest()
                      and LOOP.encode() in git('cat-file','blob',':TASKS.md').splitlines()):
                    continue
                yield path
            elif mission_violation(path,data):
                yield path


def install_or_check(install):
    root = Path(git('rev-parse', '--show-toplevel').decode().strip())
    if not (root / 'lab/CATCAS_KERNEL.md').is_file() or not (root / 'tools/qwen35-small-probe').is_dir():
        raise ValueError('Run in Neo3000')
    if subprocess.run(['git', 'config', '--get', 'core.hooksPath'],
                      stdout=subprocess.DEVNULL).returncode != 1:
        raise ValueError('Custom hook path present. Preserve it and integrate the check explicitly.')
    hook = Path(git('rev-parse', '--git-path', 'hooks/pre-commit').decode().strip())
    source = (root / 'scripts/neo_draw_guard.py').read_bytes()
    if hook.is_symlink():
        raise ValueError('Existing hook is a symlink. Left alone.')
    if install and hook.is_file() and hashlib.sha256(hook.read_bytes()).hexdigest()==PRIOR:
        if git('show','HEAD:scripts/neo_draw_guard.py')!=source:
            raise ValueError('Commit the reviewed upgrade first')
        with hook.open('r+b') as f:
            if hashlib.sha256(f.read()).hexdigest()!=PRIOR:
                raise ValueError('Hook changed')
            f.seek(0)
            f.write(source)
            f.truncate()
            f.flush()
            os.fsync(f.fileno())
    if install and not hook.exists():
        if git('show', 'HEAD:scripts/neo_draw_guard.py') != source:
            raise ValueError('Commit the reviewed guard before installation')
        with hook.open('xb') as f:
            f.write(source)
        hook.chmod(0o755)
    if not hook.is_file() or hook.read_bytes() != source or not os.access(hook, os.X_OK):
        raise ValueError('Missing, different or inactive pre-commit hook. No existing hook replaced.')
    print('Neo3000 design guard installed. OP189 only. Relay draws closed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    for name in ('install', 'status', 'preflight'):
        modes.add_argument('--'+name, action='store_true')
    args = parser.parse_args()
    if args.install or args.status:
        install_or_check(args.install)
        return 0
    paths = [] if args.preflight else list(blocked_paths())
    if args.preflight or paths:
        print(CLOSED, *paths, sep='\n', file=sys.stderr)
        return 1
    blocked = list(mission_blocks())
    if blocked:
        print('CAT_CHAT closed. Review a new model capability before changing the gate.',
              *blocked,sep='\n',file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit('CatCAS guard could not verify the index or installation: '+str(error))
