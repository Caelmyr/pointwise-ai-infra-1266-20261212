"""Operate the mural wall from the console."""
import argparse
import json
from pathlib import Path
import sys
from .api import error_status,serve
from .diagnostics import bench,demo,fuzz
from .workbench import COMMANDS,invoke


def options():
    root = argparse.ArgumentParser(prog='muraldrive')
    root.add_argument('--store',type=Path,default=Path('/tmp/muraldrive.sqlite'))
    actions = root.add_subparsers(dest='command',required=True)
    for name in COMMANDS:
        runner = actions.add_parser(name)
        runner.add_argument('--json',type=Path)
        if name in ('compile','compose','inspect-capture','projection'):
            runner.add_argument('--capture',nargs='+')
            runner.add_argument('--width',type=int,default=16)
        if name == 'compose':
            runner.add_argument('--edition')
    daemon = actions.add_parser('serve')
    daemon.add_argument('--host',default='127.0.0.1')
    daemon.add_argument('--port',type=int,default=8000)
    actions.add_parser('demo')
    for name in ('bench','fuzz'):
        probe = actions.add_parser(name)
        probe.add_argument('--rows',type=int,default=1200)
        probe.add_argument('--rounds',type=int,default=5)
        probe.add_argument('--seed',type=int,default=18)
        if name=='bench':
            probe.add_argument('--width',type=int,default=60)
    return root


def payload(args):
    if getattr(args,'capture',None):
        if args.json:
            raise ValueError('supply a JSON request or a camera file')
        body = {'files':args.capture,'width':args.width}
        if getattr(args,'edition',None) is not None:
            body['edition'] = args.edition
        return body
    if args.json:
        return json.loads(args.json.read_text(encoding='utf-8'))
    content = '' if sys.stdin.isatty() else sys.stdin.read()
    return json.loads(content) if content.strip() else {}


def execute(args):
    if args.command=='demo':
        return demo(args.store)
    if args.command in ('bench','fuzz'):
        if not 1 <= args.rows <= 16*1024 or not 1 <= args.rounds <= 1000:
            raise ValueError('choose 1 to 16,384 rows and 1 to 1000 rounds')
        if args.command=='bench':
            if args.width < 1:
                raise ValueError('batch width must be positive')
            return bench(args.rows,args.width,args.rounds,args.seed)
        return fuzz(args.rows,args.rounds,args.seed)
    return invoke(args.store,args.command,payload(args))


def main(argv=None):
    args = options().parse_args(argv)
    try:
        if args.command=='serve':
            serve(args.store,args.host,args.port)
            return 0
        result = execute(args)
    except (ValueError,OSError) as error:
        print(json.dumps({'status':error_status(error),'error':str(error)},ensure_ascii=False),file=sys.stderr)
        return 2
    print(json.dumps(result,ensure_ascii=False,sort_keys=True,indent=2))
    return 0


if __name__=='__main__':
    raise SystemExit(main())
