# SPDX-License-Identifier: Apache-2.0
"""TrailsBI: free tools that read a Power BI project: Lineage, Scan and Diff.

From Python, ``trailsbi.lineage(path)``, ``trailsbi.scan(path)`` and ``trailsbi.diff(old, new)`` run
the same commands as the command line and return what they wrote (see trailsbi.api).
"""

# The module trailsbi.scan is loaded first, so that the function below, not the module, is trailsbi.scan
# (a submodule's first import would put the module there).
from . import scan as _scan_module  # noqa: F401  isort: skip
from .api import Result, TrailsBIError, diff, lineage, scan, show
from .brand import PRODUCT, VERSION

__version__ = VERSION
__all__ = [
    "PRODUCT",
    "VERSION",
    "Result",
    "TrailsBIError",
    "__version__",
    "diff",
    "lineage",
    "scan",
    "show",
]
