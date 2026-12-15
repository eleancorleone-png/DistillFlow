"""Observer-only console. A confirmation flag is a guard, never proof of authority."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat

from .personal_rt_custody import Custody
from .personal_rt_observer import _parse, _terminal, observe_once, validate_request


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError('invalid arguments')  # never echo argv


def _args(argv):
    parser = _Parser(prog='personal_rt_observer', allow_abbrev=False)
    verbs = parser.add_subparsers(dest='verb', required=True)
    for name in ('init', 'observe', 'read'):
        child = verbs.add_parser(name, allow_abbrev=False)
        child.add_argument('database', type=Path)
        child.add_argument('registration_sha256')
        if name == 'init':
            child.add_argument('registration', type=Path)
        if name != 'read':
            child.add_argument('request', type=Path)
        if name == 'observe':
            child.add_argument('--confirm-authorized-public-trial', action='store_true', required=True)
    return parser.parse_args(argv)


def _load(path, limit):
    # Operator stages files under protected local parents, not candidate paths.
    if not path.is_absolute() or '..' in path.parts or path.drive.startswith('\\\\'):
        raise ValueError('staging')
    if os.name == 'nt' and any(':' in part or part.endswith((' ', '.')) for part in path.parts[1:]):
        raise ValueError('staging')
    for item in (path, *path.parents):
        info = item.lstat()
        expected = stat.S_ISREG if item == path else stat.S_ISDIR
        if not expected(info.st_mode) or getattr(info, 'st_file_attributes', 0) & 1024:
            raise ValueError('staging')
    with path.open('rb') as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError('staging')
        data = stream.read(limit + 1)
    if not 0 < len(data) <= limit:
        raise ValueError('size')
    return data


def _binding(spec):
    return {key: spec[key] for key in ('project', 'attempt_id', 'event')}


def _apply(args):
    pin = args.registration_sha256
    if not re.fullmatch('[0-9a-f]{64}', pin):
        raise ValueError('pin')
    if args.verb == 'init':
        raw = _load(args.registration, 16384)
    else:
        store = Custody(args.database, pin)
        row = store.read()
        if args.verb == 'read':
            return row
        if row['status'] != 'READY':
            raise ValueError('not ready')
        raw = row['registration']
    if hashlib.sha256(raw).hexdigest() != pin:
        raise ValueError('pin mismatch')
    binding = _binding(_parse(raw))
    body = _load(args.request, 131072)
    validate_request(raw, body=body, **binding)
    if args.verb == 'init':
        store = Custody.create(args.database, raw, hashlib.sha256(body).hexdigest())
    else:
        observe_once(store, body=body, **binding)
    return store.read()


def main(argv=None):
    report = dict(status='HOLD', independent_qualified=False, formal_accepted=False,
                  terminal_release_allowed=False, native_loss=None, physical_tokens=None,
                  actual_bill=None, provider_input_tokens=None, provider_output_tokens=None)
    try:
        args = _args(argv)
        row = _apply(args)
        status, terminal = row['status'], row['terminal']
        if status not in ('READY', 'UNKNOWN', 'OBSERVED') or terminal not in (None, 'stop', 'length', 'unknown'):
            raise ValueError('state')
        for key in ('registration_sha256', 'expected_request_sha256', 'request_sha256', 'response_sha256'):
            value = row[key]
            if value is not None and not re.fullmatch('[0-9a-f]{64}', value):
                raise ValueError('digest')
            report[key] = value
        if status == 'OBSERVED':
            transport = row['transport']
            if (transport is None or transport['http_status'] != 200 or
                not transport['json_media_type'] or not transport['within_deadline']):
                raise ValueError('transport mismatch')
            binding = _binding(_parse(row['registration']))
            model = validate_request(row['registration'], body=row['request'], **binding)
            if _terminal(row['response'], model) != terminal:
                raise ValueError('terminal mismatch')
            resp = _parse(row['response'])
            report.update(provider_input_tokens=resp['prompt_eval_count'],
                          provider_output_tokens=resp['eval_count'])
        report.update(status=status, terminal=terminal, transport=row['transport'],
                      request_bytes=len(row['request']) if row['request'] is not None else None,
                      response_bytes=len(row['response']) if row['response'] is not None else None)
        if status == 'OBSERVED':
            code = 0 if terminal == 'stop' else 3
        else:
            code = 0 if status == 'READY' and args.verb != 'observe' else 1
    except (Exception, KeyboardInterrupt):
        code = 1  # private errors never reach console; reconcile only through read
    print(json.dumps(report, sort_keys=True))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
