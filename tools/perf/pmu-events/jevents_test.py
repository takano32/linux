#!/usr/bin/env python3
# SPDX-License-Identifier: (LGPL-2.1 OR BSD-2-Clause)
"""Check that the event and metric JSON only uses keys jevents.py reads.

jevents.py picks fields out of each JSON object by name: jd.get('X'),
jd['X'], 'X' in jd and the ('X', 'modifier=') table that builds the event
string.  A key it never names is dropped silently -- the build succeeds and
the entry is just missing a description or a config bit.  Such a key is
either a typo in the JSON or a field jevents.py should learn to read; both
need a human, and both are cheap to spot here.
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
    # Names the counters an event can be programmed on, written by hand in
    # the Intel event tables.  Nothing in tools/perf reads it.
    'Counter',
    # Read by metric.py, which checks that the events a metric expression
    # names exist; jevents.py has no use for it.
    'Experimental',
    # Describe the PMU at the top of counter.json.  Nothing in tools/perf
    # reads them.
    'CountersNumFixed',
    'CountersNumGeneric',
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


# The only JSON files that are not a list of event or metric objects: they
# map a metric group name to its description, so their keys are data and
# there is no field name to check.  Every other file must be a list, which
# is asserted rather than skipped: a file that turns into an object would
# otherwise pass without a single object being looked at.
NOT_EVENTS = ('metricgroups.json', 'extra-metricgroups.json')


def event_objects(path):
    """Yield the event and metric objects of one JSON file.

    Every top level object is checked, not only the ones that carry
    EventName or MetricName: a typo in one of those keys would hide the
    object from the check, which is the case it is meant to catch.
    """
    if os.path.basename(path) in NOT_EVENTS:
        return
    with open(path, encoding='utf-8') as f:
        try:
            data = json.load(f)
        except json.JSONDecodeError as e:
            raise AssertionError(f'{path}: {e}') from e
    if not isinstance(data, list):
        raise AssertionError(f'{path}: top level is not a JSON list')
    for obj in data:
        if not isinstance(obj, dict):
            raise AssertionError(f'{path}: {obj!r:.40} is not an object')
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
        # reason.  event_objects() asserts the shape of every other file, so
        # these two counts only have to be non-zero.
        self.assertGreater(files, 0)
        self.assertGreater(objects, 0)

        if not unread:
            return
        # Every object would otherwise be reported: a key that jevents.py
        # stops naming must not turn into a build log of tens of thousands
        # of lines.
        unique = sorted(set(unread))
        detail = '\n  '.join(f'{path}: {key!r}' for path, key in unique[:20])
        if len(unique) > 20:
            detail += f'\n  ... and {len(unique) - 20} more'
        self.fail('%d key(s) in %d file(s) are not read by jevents.py, '
                  'or the extractor above is out of date:\n  %s'
                  % (len(unique), len({p for p, _ in unread}), detail))


if __name__ == '__main__':
    unittest.main()
