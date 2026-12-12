"""SQLite store owning the install state and both controller address buffers."""
from contextlib import contextmanager
import sqlite3


VERSION = 1
TABLES = (
    'CREATE TABLE IF NOT EXISTS wall (singleton INTEGER PRIMARY KEY CHECK(singleton=1), body TEXT NOT NULL)',
    '''CREATE TABLE IF NOT EXISTS scans (scan TEXT PRIMARY KEY, epoch INTEGER NOT NULL UNIQUE,
                           request TEXT NOT NULL, result TEXT NOT NULL)''',
    'CREATE TABLE IF NOT EXISTS frames (frame TEXT PRIMARY KEY, body TEXT NOT NULL)',
    '''CREATE TABLE IF NOT EXISTS emissions (attempt TEXT PRIMARY KEY,
                           frame TEXT NOT NULL REFERENCES frames(frame),
                           request TEXT NOT NULL, result TEXT NOT NULL)''',
    '''CREATE TABLE IF NOT EXISTS lamps (address TEXT PRIMARY KEY, brightness INTEGER NOT NULL,
                            attempt TEXT NOT NULL REFERENCES emissions(attempt))''',
    'CREATE INDEX IF NOT EXISTS emissions_frame ON emissions(frame)',
    '''CREATE TABLE IF NOT EXISTS compositions (edition TEXT PRIMARY KEY, content TEXT NOT NULL,
                           frame TEXT NOT NULL REFERENCES frames(frame), report TEXT NOT NULL)''',
)


@contextmanager
def transaction(db, writable):
    db.execute('BEGIN IMMEDIATE' if writable else 'BEGIN')
    try:
        yield db
        db.commit()
    except BaseException:
        if db.in_transaction:
            db.rollback()
        raise


def version(db):
    revision = db.execute('PRAGMA user_version').fetchone()[0]
    if revision not in (0,VERSION):
        raise ValueError(f'unsupported wall store version {revision}')
    return revision


def initialize(db):
    revision = version(db)
    with transaction(db,True):
        for statement in TABLES:
            db.execute(statement)
        if revision == 0:
            db.execute(f'PRAGMA user_version={VERSION}')


@contextmanager
def connect(path):
    db = sqlite3.connect(path,timeout=5,isolation_level=None)
    try:
        db.execute('PRAGMA foreign_keys=ON')
        initialize(db)
        yield db
    finally:
        db.close()
