"""MKC-494: the development agent's own cases for the upgrade rule (decision 195).

The `&&` split must not cut through a quoted string: `echo "x && apt-get upgrade -y && y"`
runs no upgrade, so a RUN with a quote left open in one of its `&&` pieces is not read as
the apt RUN.
"""

import pytest

from tests.test_check_containers_494 import CLEAN, INSTALL, UPDATE, UPGRADE, _run, _variant


@pytest.mark.parametrize(
    "echo",
    [
        'echo "x && apt-get upgrade -y && y"',
        "echo 'x && apt-get upgrade -y && y'",
        'echo "apt-get upgrade -y && done"',
    ],
)
def test_an_upgrade_inside_quotes_across_and_and_fails(tmp_path, echo):
    found = _variant(tmp_path, _run(UPDATE, echo, INSTALL, CLEAN))
    assert [p for p in found if "upgrade" in p], echo


def test_a_quoted_argument_elsewhere_in_the_run_still_passes(tmp_path):
    apt = _run(UPDATE, UPGRADE, INSTALL, 'echo "done"', CLEAN)
    assert _variant(tmp_path, apt) == []
