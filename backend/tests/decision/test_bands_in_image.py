"""MKC-48 (coordinator ruling 6): the image ships the pinned decision bands.

In the image `mkc` is installed into the venv, so `BANDS_FILE` (`parents[3] / "data"`)
points where nothing is. The runtime stage copies `decision_bands.yaml` and points
`MKC_DECISION_BANDS_FILE` at it, as for the advisor's data files (MKC-37).
"""

import re
from pathlib import PurePosixPath

from tests.advisor.test_rules_in_image import BACKEND, _runtime, _shipped

SOURCE = "data/decision_bands.yaml"


def test_the_image_ships_the_bands_file_and_points_at_it() -> None:
    assert (BACKEND / SOURCE).is_file()
    assert _shipped(SOURCE), f"the runtime stage needs `COPY {SOURCE} <path>`"
    found = re.search(r"MKC_DECISION_BANDS_FILE=(\S+)", _runtime())
    assert found is not None, "the runtime stage must set MKC_DECISION_BANDS_FILE"
    assert PurePosixPath(found.group(1)) in _shipped(SOURCE)
