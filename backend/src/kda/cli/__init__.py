"""Command-line composition roots.

A slice's own CLI lives in the slice — `knowledge_graph.cli` ingests the exercise table,
`mastery.fit_cli` fits parameters — because each touches only what it owns. A command that
spans slices cannot: ADR-0001 forbids a slice reaching into another's repository, and that is
the right rule, so cross-slice commands are assembled here instead, exactly as `kda.api`
assembles the HTTP surface.
"""
