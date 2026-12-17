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
PRIOR = '13120855df8c5f59e7873fa5d4440f054d26217c32af8725b8283e308ca2a388'
REVISION = '- [ ] CAT_CHAT / OP190 / native qualification then blind revision in V16'
DISCOVERY = '- [ ] CAT_CHAT / OP195 / exact V16 public parity / live'
PIN = 'ddc4e22e968e44c331bf5695fc5ef2eba89609d94416265eb82adb547ff09e96'


def admitted(path, data):
    """Stage one public CPU parity contract, never a draw. No imports from the index."""
    live = 'tools/qwen35-small-probe/qtape/holo/catinf/live.py'
    required = {'TASKS.md', 'scripts/neo_mission.py', 'lab/MISSION.md',
                'lab/neo-loop-189-live.json', live}
    try:
        raw = git('cat-file', 'blob', ':lab/mission.json')
        if hashlib.sha256(raw).hexdigest() != PIN:
            return False
        c = json.loads(raw)
        if set(c) != {'stage', 'mode', 'arm', 'controller', 'binaries', 'sources'}:
            return False
        if (c['stage'], c['mode'], c['arm']) != ('OP195', 'qualify', 'live'):
            return False
        if c['binaries'] != {
            'guest': 'c4076b4d795d5b604a9f93651925e8410fb57374f7cbd008cf2dbd304cf55df2',
            'native': '22cd74aa1dd95d5bfba78bf91d8b301ed7c6de42650e3e594754b239729d8d64',
        }:
            return False
        sources = c['sources']
        if not isinstance(sources, dict) or not required <= set(sources):
            return False
        if 'scripts/neo_draw_guard.py' in sources:
            return False
        staged = {}
        for name, digest in sources.items():
            if (not isinstance(name, str) or not name or name.startswith(('/', ':'))
                    or '..' in name.split('/') or name.casefold() == 'agents.md'):
                return False
            blob = git('cat-file', 'blob', ':' + name)
            if hashlib.sha256(blob).hexdigest() != digest:
                return False
            staged[name] = blob
        if c['controller'] != sources[live]:
            return False
        tasks = staged['TASKS.md']
        first = re.search(rb'^\s*[-*+]\s+\[ \].*$', tasks, re.M)
        if (first is None or first.group().strip() != DISCOVERY.encode()
                or tasks.splitlines().count(DISCOVERY.encode()) != 1):
            return False
        if path == 'lab/mission.json':
            return data == raw
        return path in sources and data == staged[path]
    except (KeyError, TypeError, ValueError, RecursionError,
            subprocess.CalledProcessError):
        return False


def mission_violation(path, data):
    """Closed queue. Inspect staged bytes only. Never run proposed code."""
    p = path.casefold()
    if p == 'tasks.md':
        first = re.search(rb'^\s*[-*+]\s+\[ \].*$', data, re.M)
        return not first or first.group().strip() !=STOP.encode()
    if p == 'lab/mission.json':
        try:
            c=json.loads(data)
            return c!=dict(stage='OP190',mode='closed',claim='bounded-policy') and c!=dict(stage='OP195',mode='closed',claim='parity-only')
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
            if mission_violation(path,data) and not admitted(path,data):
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
    print('Neo3000 design guard installed. OP195 public parity only. Blind draws closed.')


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
