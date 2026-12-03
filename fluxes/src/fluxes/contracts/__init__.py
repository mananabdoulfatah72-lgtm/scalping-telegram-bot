"""Data contracts exchanged between layers (immutable dataclasses with checked invariants).

A contract object that violates its invariants cannot be constructed: the error surfaces
at the boundary where bad data enters, never deep inside an engine.
"""
