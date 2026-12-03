"""Data-quality engine (section 8): monitors publish QualityAssessments, the gate decides.

Feed id convention: ``<source>:<instrument-or-channel>[:<stream>]``, e.g. ``federgex:SPX``,
``rithmic:ESZ6:trades``, ``rithmic:ESZ6:depth``, ``rithmic:connection``, ``clock:rithmic``.
Every monitor is pure (time is passed in), so live and replay behave identically.
"""
