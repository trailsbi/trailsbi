# SPDX-License-Identifier: Apache-2.0
"""TrailsBI: free tools that read a Power BI project: Lineage, Scan and Diff.

From Python, ``trailsbi.lineage(path)``, ``trailsbi.scan(path)`` and ``trailsbi.diff(old, new)`` run
the same commands as the command line and return what they wrote (see trailsbi.api).
``trailsbi.where_used(path, name)`` says where a measure, column or table is used.
``trailsbi.fabric`` reads the reports and semantic models of a Fabric workspace into a folder.
"""

# The module trailsbi.scan is loaded first, so that the function below, not the module, is trailsbi.scan
# (a submodule's first import would put the module there).
from . import scan as _scan_module  # noqa: F401  isort: skip
from .api import Result, TrailsBIError, diff, lineage, scan, show
from .brand import PRODUCT, VERSION
from .where_used import WhereUsed, where_used

__version__ = VERSION
__all__ = [
    "PRODUCT",
    "VERSION",
    "Result",
    "TrailsBIError",
    "__version__",
    "WhereUsed",
    "diff",
    "lineage",
    "scan",
    "show",
    "where_used",
]
