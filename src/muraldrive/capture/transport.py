"""Microbatch readers for file capture and board-station payloads."""
from itertools import islice
import json
from pathlib import Path
from ..canvas.contracts import integer, shape


def windows(iterable, width):
    rest = iter(iterable)
    while block := list(islice(rest,width)):
        yield block


def source(path):
    with Path(path).open(encoding='utf-8') as stream:
        for index,line in enumerate(stream,1):
            if not line.strip():
                continue
            try:
                yield json.loads(line)
            except json.JSONDecodeError as invalid:
                raise ValueError(f'{path}:{index}: invalid JSON pixel') from invalid


def blocks(body):
    if isinstance(body,dict) and 'files' in body:
        shape(body,'files width','file capture')
        width = integer(body['width'],'width',1,100000)
        if not isinstance(body['files'],list) or not body['files']:
            raise ValueError('supply a non-empty file list')
        for filename in body['files']:
            if not isinstance(filename,str):
                raise ValueError('filenames must be strings')
            yield from windows(source(filename),width)
    else:
        shape(body,'blocks','capture')
        if not isinstance(body['blocks'],list):
            raise ValueError('blocks must be an array')
        yield from body['blocks']
