"""Isolated reader for the unchanged 183 row and tape formats."""
import importlib.util
from heads184 import l,g,ID,HERE,Q,wire183,meta,file,packet,check


def modules():
    return [HERE/'station184.py',*wire183.modules()]


def reader():
    spec=importlib.util.spec_from_file_location('reader184',Q/'wire183.py')
    w=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(w)
    w.ID,w.file,w.meta,w.modules,w.apply=ID,file,meta,modules,g.apply
    return w


audit=reader()


def launch(role,p,deny):
    check(role in ('blind','relay','swap-relay'),'role')
    old=l.ID
    try:
        l.ID=ID+('-swap' if role=='swap-relay' else '')
        l.run('blind' if role=='blind' else 'relay',packet(**p),modules(),deny)
    finally:
        l.ID=old
