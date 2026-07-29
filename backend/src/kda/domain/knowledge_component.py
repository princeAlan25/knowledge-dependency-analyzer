from typing import NewType

# The Junyi exercise name is the natural key and is stable across the dataset, so it is used
# directly as the identifier rather than a surrogate integer. Every slice that names a
# knowledge component uses this type, which keeps a raw str from being passed where an
# identifier is meant.
KnowledgeComponentId = NewType("KnowledgeComponentId", str)
