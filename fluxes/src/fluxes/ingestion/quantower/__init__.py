"""Quantower data bridge: ES/MES market data from the user's Quantower (Rithmic connection).

State (keep in sync with docs/07): tested on the live feed on the user's PC on 2026-12-04 (acceptance
tests on MESZ6 and ESZ6; order-flow engine replayed on a real recording, then followed live). Not yet
provoked live: a cut of the Rithmic connection itself.

* ``protocol``       strict parsing of the bridge lines (JSON, protocol v1);
* ``receiver``       asyncio TCP server bound to 127.0.0.1 only;
* ``recorder``       exact-bytes archive of the stream, which links are recorded, and its replay;
* ``acceptance``     the 8 live acceptance criteria (depth, MBP/MBO, timestamps, losses, disconnections);
* ``recette``        orchestration of the acceptance test used by the command line;
* ``orderflow_feed`` the order-flow engine fed by the archive (replay) or the live link (follow).

The bridge itself (C#, ``bridges/quantower``) has no access to orders, positions or accounts.
"""
