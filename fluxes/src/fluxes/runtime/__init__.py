"""Process orchestration (Phase 2+): clocks, data-mode guard, task supervision, graceful shutdown.

The ONLY layer allowed to read the wall clock for decisions; engines receive time as input.
"""
