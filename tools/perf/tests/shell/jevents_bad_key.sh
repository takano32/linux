#!/bin/sh
# SPDX-License-Identifier: GPL-2.0
# Check jevents.py reports unknown keys as errors (no_mlock)
#
# A key that is spelled differently is dropped without a word, so jevents.py
# compares the keys of each object in a table against the keys it reads and
# fails on anything else.

jevents=$(dirname "$0")/../../pmu-events/jevents.py
python=${PYTHON:-python3}

# An installed perf has the test but not the generator, and a python that
# cannot run the generator is not a failure of the check.
[ -r "${jevents}" ] || exit 2
command -v "${python}" > /dev/null || exit 2

tmp=$(mktemp -d)
trap 'rm -rf "${tmp}"' EXIT
tables="${tmp}/arch/x86/model"
mkdir -p "${tables}" "${tmp}/arch/common"
printf '[]\n' > "${tmp}/arch/common/empty.json"
printf '[{"EventName": "a", "NotAKey": "x"}]\n' > "${tables}/events.json"

if "${python}" "${jevents}" x86 all "${tmp}/arch" \
    "${tmp}/pmu-events.c" "${tmp}/pmu-events-string.c" 2> "${tmp}/err"; then
  echo "jevents.py accepted a key it does not read" >&2
  exit 1
fi
grep -q "NotAKey" "${tmp}/err" || {
  echo "jevents.py failed without naming the key" >&2
  cat "${tmp}/err" >&2
  exit 1
}

exit 0
