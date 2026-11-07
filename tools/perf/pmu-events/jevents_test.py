#!/usr/bin/env python3
# SPDX-License-Identifier: (LGPL-2.1 OR BSD-2-Clause)
"""Check that the event and metric JSON only uses keys jevents.py reads.

jevents.py picks fields out of each JSON object by name: jd.get('X'),
jd['X'], 'X' in jd and the ('X', 'modifier=') table that builds the event
string.  A key it never names is dropped silently -- the build succeeds and
the entry is just missing a description or a config bit.  Such a key is
either a typo in the JSON or a field jevents.py should learn to read; both
need a human, and both are cheap to spot here.

Run from tools/perf:  python3 pmu-events/jevents_test.py
"""

import json
import os
import re
import unittest

SRC_DIR = os.path.dirname(os.path.abspath(__file__))
JEVENTS_PY = os.path.join(SRC_DIR, 'jevents.py')
ARCH_DIR = os.path.join(SRC_DIR, 'arch')

# Keys jevents.py ignores on purpose.  A key belongs here only when some
# other code consumes it or nothing does, and the reason must be written
# down; the list is not a place to silence a typo.
IGNORED = {
    # Written by the vendor generators, read by nothing in tools/perf.
    'Counter',
    # Read by metric.py, which checks that the events a metric expression
    # names exist; jevents.py has no use for it.
    'Experimental',
}

# Every way jevents.py spells a JSON key.  If jevents.py stops using one of
# these forms, TestKeyExtraction fails rather than letting the extractor
# quietly return an empty set.
KEY_PATTERNS = (
    re.compile(r"jd\.get\(\s*'([A-Za-z_][A-Za-z0-9_]*)'"),
    re.compile(r"jd\[\s*'([A-Za-z_][A-Za-z0-9_]*)'\s*\]"),
    re.compile(r"'([A-Za-z_][A-Za-z0-9_]*)'\s+in\s+jd(?![.\w])"),
    re.compile(r"\(\s*'([A-Za-z_][A-Za-z0-9_]*)'\s*,\s*'[a-z_]+='"),
)


def extract_keys(source):
    """Return the JSON keys named by the jevents.py source."""
    keys = set()
    for pattern in KEY_PATTERNS:
        keys.update(pattern.findall(source))
    return keys


def read_keys():
    """Return the JSON keys named by the jevents.py in this tree."""
    with open(JEVENTS_PY, encoding='utf-8') as f:
        return extract_keys(f.read())


def json_files(directory):
    """Yield every JSON file under directory, in a stable order."""
    for root, dirs, files in os.walk(directory):
        dirs[:] = sorted(d for d in dirs if d != '__pycache__')
        for name in sorted(files):
            if name.endswith('.json'):
                yield os.path.join(root, name)


# Files that hold per-PMU metadata rather than events or metrics.
NOT_EVENTS = ('counter.json',)


def event_objects(path):
    """Yield the event and metric objects of one JSON file.

    Every top level object is checked, not only the ones that carry
    EventName or MetricName: a typo in one of those keys would hide the
    object from the check, which is the case it is meant to catch.
    """
    if os.path.basename(path) in NOT_EVENTS:
        return
    with open(path, encoding='utf-8') as f:
        data = json.load(f)
    for obj in data:
        if isinstance(obj, dict):
            yield obj


class TestKeyExtraction(unittest.TestCase):
    """Guard the extractor, so an empty key set cannot pass quietly."""

    def test_every_pattern_matches(self):
        with open(JEVENTS_PY, encoding='utf-8') as f:
            source = f.read()
        for pattern in KEY_PATTERNS:
            with self.subTest(pattern=pattern.pattern):
                self.assertNotEqual(pattern.findall(source), [],
                                    f'no match for {pattern.pattern}')

    def test_known_keys_are_found(self):
        keys = read_keys()
        for key in ('EventName', 'MetricName', 'BriefDescription',
                    'PublicDescription', 'AnyThread', 'SliceId'):
            with self.subTest(key=key):
                self.assertIn(key, keys)


class TestJsonKeys(unittest.TestCase):

    def test_keys_are_read_by_jevents(self):
        keys = read_keys()
        files = 0
        objects = 0
        unread = []
        for path in json_files(ARCH_DIR):
            files += 1
            for obj in event_objects(path):
                objects += 1
                for key in obj:
                    if key not in keys and key not in IGNORED:
                        unread.append((os.path.relpath(path, SRC_DIR), key))

        # A run that read no files or no objects would pass for the wrong
        # reason.
        self.assertGreater(files, 100)
        self.assertGreater(objects, 50000)

        for path, key in sorted(unread):
            with self.subTest(path=path, key=key):
                self.assertFalse(key not in keys and key not in IGNORED,
                                 f'{path}: key {key!r} is not read by jevents.py')


if __name__ == '__main__':
    unittest.main()
