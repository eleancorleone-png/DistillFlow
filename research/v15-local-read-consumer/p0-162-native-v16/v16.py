"""Guarded, local synthetic version store; pins are not authentication."""
import base64
import hashlib
import json
import re
import sqlite3
from contextlib import closing

from storage import Store, Hold, _SCHEMA, _check, _validate

ROLES = ('decision', 'evidence', 'policy')
SCHEMA = 'DF-V15-V16-VERSION/1'
SCOPE = 'LOCAL_SYNTHETIC_CONTINUATION_ONLY'
DDL = (
    'CREATE TABLE v16_projects(project_id TEXT PRIMARY KEY,version INTEGER NOT NULL,manifest_sha TEXT NOT NULL,manifest_size INTEGER NOT NULL)',
    'CREATE TABLE v16_occurrences(operation_id TEXT PRIMARY KEY,project_id TEXT NOT NULL,version INTEGER NOT NULL,candidate_sha TEXT NOT NULL,manifest_sha TEXT NOT NULL,manifest_size INTEGER NOT NULL)',
)


class Unknown(Exception):
    """Commit outcome not established; do not replay."""


def require(ok):
    if not ok:
        raise Hold('INVALID_OR_MISMATCH')


def canonical(value):
    return (json.dumps(value, sort_keys=True, separators=(',', ':'),
                       ensure_ascii=False, allow_nan=False) + '\n').encode('utf-8')


def digest(data):
    return hashlib.sha256(data).hexdigest()


def unique_pairs(pairs):
    out = {}
    for k, v in pairs:
        require(k not in out)
        out[k] = v
    return out


def parse(data):
    def reject_constant(_):
        raise Hold('NONFINITE')
    return json.loads(data.decode('utf-8', errors='strict'),
                      object_pairs_hook=unique_pairs, parse_constant=reject_constant)


def keys(obj, *names):
    require(type(obj) is dict and set(obj) == set(names))


def hexstr(value, n):
    require(type(value) is str and re.fullmatch('[0-9a-f]{%d}' % n, value) is not None)


def version(value):
    require(type(value) is int and 1 <= value <= 16)


def ref(data):
    return {'sha256': digest(data), 'size': len(data)}


def check_ref(value):
    keys(value, 'sha256', 'size')
    hexstr(value['sha256'], 64)
    require(type(value['size']) is int and 1 <= value['size'] <= 32768)


def check_checkpoint(value):
    keys(value, 'store', 'generation', 'head')
    hexstr(value['store'], 32)
    hexstr(value['head'], 64)
    require(type(value['generation']) is int and value['generation'] >= 0)


def body_for(role):
    keys(role, 'sha256', 'size', 'body_base64')
    check_ref({k: role[k] for k in ('sha256', 'size')})
    require(type(role['body_base64']) is str and len(role['body_base64']) <= 43692)
    data = base64.b64decode(role['body_base64'], validate=True)
    require(base64.b64encode(data).decode('ascii') == role['body_base64'])
    _check(data, role['sha256'], role['size'])
    data.decode('utf-8', errors='strict')
    return data


def parse_request(op, raw):
    q = parse(raw)
    if op in ('commit', 'commit-before', 'commit-after'):
        keys(q, 'checkpoint', 'project', 'version', 'expected_tip', 'operation_id', 'roles')
        version(q['version'])
        hexstr(q['operation_id'], 32)
        if q['expected_tip'] is not None:
            check_ref(q['expected_tip'])
        keys(q['roles'], *ROLES)
        for role in q['roles'].values():
            body_for(role)
    elif op == 'read':
        keys(q, 'checkpoint', 'project', 'selection', 'roles')
        s = q['selection']
        require(type(s) is dict)
        if s.get('type') == 'CURRENT':
            keys(s, 'type')
        else:
            keys(s, 'type', 'version')
            require(s['type'] == 'VERSION')
            version(s['version'])
        roles = q['roles']
        require(type(roles) is list and 1 <= len(roles) <= 3)
        require(all(type(r) is str and r in ROLES for r in roles))
        require(len(set(roles)) == len(roles))
    elif op == 'verify':
        keys(q, 'checkpoint', 'project', 'operation_id', 'candidate_sha256', 'version', 'manifest')
        hexstr(q['operation_id'], 32)
        hexstr(q['candidate_sha256'], 64)
        version(q['version'])
        check_ref(q['manifest'])
    else:
        raise Hold('UNKNOWN_OPERATION')
    check_checkpoint(q['checkpoint'])
    hexstr(q['project'], 64)
    return q


def schema_rows(db):
    return db.execute("SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name").fetchall()


def has_v16(db):
    # Exact legacy tables and append-only triggers remain present. No foreign schema.
    actual = schema_rows(db)
    with closing(sqlite3.connect(':memory:')) as reference:
        reference.executescript(_SCHEMA)
        legacy = schema_rows(reference)
        for statement in DDL:
            reference.execute(statement)
        extended = schema_rows(reference)
    require(actual == legacy or actual == extended)
    return actual == extended


def checkpoint(db):
    """Same ordered checkpoint as Store.checkpoint, in caller's transaction."""
    require(db.execute('PRAGMA integrity_check').fetchall() == [('ok',)])
    ids = db.execute('SELECT id FROM identity').fetchall()
    require(len(ids) == 1)
    identity = ids[0][0]
    hexstr(identity, 32)
    h = hashlib.sha256(('aem06:v1:' + identity).encode('ascii'))
    count = 0
    for seq, sha, size, tier, data in db.execute(
            'SELECT seq,sha,size,tier,body FROM objects ORDER BY seq'):
        count += 1
        require(seq == count)
        _validate(sha, size, tier)
        _check(data, sha, size)
        h.update(f'{seq}:{sha}:{size}:{tier}\n'.encode('ascii'))
    return {'store': identity, 'generation': count, 'head': h.hexdigest()}


def fetch_private(db, claim):
    check_ref(claim)
    row = db.execute('SELECT size,tier,body FROM objects WHERE sha=?',
                     (claim['sha256'],)).fetchone()
    require(row is not None and row[:2] == (claim['size'], 'private'))
    _check(row[2], claim['sha256'], claim['size'])
    row[2].decode('utf-8', errors='strict')
    return row[2]


def put_private(db, data):
    claim = ref(data)
    check_ref(claim)
    row = db.execute('SELECT size,tier,body FROM objects WHERE sha=?',
                     (claim['sha256'],)).fetchone()
    if row is None:
        db.execute('INSERT INTO objects(sha,size,tier,body) VALUES (?,?,?,?)',
                   (claim['sha256'], claim['size'], 'private', data))
    else:
        require(row == (claim['size'], 'private', data))
    return claim


def read_chain(db, project, n, tip):
    """Validate all versions through v1, retaining only refs/metadata."""
    version(n)
    chain = {}
    for i in range(n, 0, -1):
        raw = fetch_private(db, tip)
        m = parse(raw)
        keys(m, 'schema', 'scope', 'project', 'version', 'roles', 'previous')
        require(canonical(m) == raw)
        require(m['schema'] == SCHEMA and m['scope'] == SCOPE and m['project'] == project)
        version(m['version'])
        require(m['version'] == i)
        keys(m['roles'], *ROLES)
        for r in m['roles'].values():
            fetch_private(db, r)
        chain[i] = (tip, m)
        tip = m['previous']
        if i > 1:
            check_ref(tip)
        else:
            require(tip is None)
    return chain


def validate_index(db):
    """Each durable version has exactly one matching occurrence."""
    projects = {}
    expected = {}
    for project, n, sha, size in db.execute(
            'SELECT project_id,version,manifest_sha,manifest_size FROM v16_projects'):
        hexstr(project, 64)
        chain = read_chain(db, project, n, {'sha256': sha, 'size': size})
        projects[project] = chain
        for i, (tip, _) in chain.items():
            expected[(project, i)] = tip
    seen = set()
    for opid, project, n, candidate, sha, size in db.execute(
            'SELECT operation_id,project_id,version,candidate_sha,manifest_sha,manifest_size FROM v16_occurrences'):
        hexstr(opid, 32)
        hexstr(project, 64)
        version(n)
        hexstr(candidate, 64)
        claim = {'sha256': sha, 'size': size}
        check_ref(claim)
        k = (project, n)
        require(k in expected and k not in seen and expected[k] == claim)
        seen.add(k)
    require(seen == set(expected))
    return projects


def commit(db, q, projects):
    project, n, opid = q['project'], q['version'], q['operation_id']
    chain = projects.get(project)
    if chain is None:
        require(n == 1 and q['expected_tip'] is None)
    else:
        last = max(chain)
        require(n == last + 1 and q['expected_tip'] == chain[last][0])
    require(db.execute('SELECT 1 FROM v16_occurrences WHERE operation_id=?', (opid,)).fetchone() is None)
    roles = {name: put_private(db, body_for(q['roles'][name])) for name in ROLES}
    manifest = put_private(db, canonical(dict(schema=SCHEMA, scope=SCOPE, project=project,
                                               version=n, roles=roles, previous=q['expected_tip'])))
    candidate = digest(canonical(q))
    if chain is None:
        db.execute('INSERT INTO v16_projects VALUES (?,?,?,?)',
                   (project, n, manifest['sha256'], manifest['size']))
    else:
        old = q['expected_tip']
        cursor = db.execute('UPDATE v16_projects SET version=?,manifest_sha=?,manifest_size=? '
                            'WHERE project_id=? AND version=? AND manifest_sha=? AND manifest_size=?',
                            (n, manifest['sha256'], manifest['size'], project, n-1,
                             old['sha256'], old['size']))
        require(cursor.rowcount == 1)
    db.execute('INSERT INTO v16_occurrences VALUES (?,?,?,?,?,?)',
               (opid, project, n, candidate, manifest['sha256'], manifest['size']))
    return canonical(dict(status='COMMITTED', operation_id=opid, candidate_sha256=candidate,
                          version=n, manifest=manifest, checkpoint=checkpoint(db)))


def inspect(db, op, q, projects):
    chain = projects.get(q['project'])
    require(chain is not None)
    latest = max(chain)
    if op == 'read':
        sel = q['selection']
        n = latest if sel['type'] == 'CURRENT' else sel['version']
        require(n in chain)
        tip, m = chain[n]
        roles = {}
        for name in q['roles']:
            r = m['roles'][name]
            roles[name] = dict(r, body_base64=base64.b64encode(fetch_private(db, r)).decode('ascii'))
        return canonical(dict(status='READ', project=q['project'], version=n, manifest=tip, roles=roles))
    tip = chain[latest][0]
    require(q['version'] == latest and q['manifest'] == tip)
    row = db.execute('SELECT project_id,version,candidate_sha,manifest_sha,manifest_size '
                     'FROM v16_occurrences WHERE operation_id=?', (q['operation_id'],)).fetchone()
    require(row == (q['project'], latest, q['candidate_sha256'], tip['sha256'], tip['size']))
    return canonical(dict(status='COMMITTED_VERIFIED', operation_id=q['operation_id'],
                          candidate_sha256=q['candidate_sha256'], version=latest, manifest=tip))


def execute(op, path, raw):
    q = parse_request(op, raw)
    writing = op in ('commit', 'commit-before', 'commit-after')
    commit_attempted = False
    try:
        with Store(path)._db(write=writing) as db:
            db.execute('BEGIN IMMEDIATE' if writing else 'BEGIN')
            extended = has_v16(db)
            require(checkpoint(db) == q['checkpoint'])
            if not extended:
                require(writing)
                for statement in DDL:
                    db.execute(statement)
            projects = validate_index(db)
            if not writing:
                return 0, inspect(db, op, q, projects)
            result = commit(db, q, projects)
            if op == 'commit-before':
                db.rollback()
                return 73, b''
            commit_attempted = True
            db.commit()
            if op == 'commit-after':
                return 74, b''
            return 0, result
    except BaseException as exc:
        if commit_attempted:
            # Even a context-exit failure after commit may obscure durability.
            raise Unknown('COMMIT_OUTCOME_UNKNOWN') from exc
        raise
