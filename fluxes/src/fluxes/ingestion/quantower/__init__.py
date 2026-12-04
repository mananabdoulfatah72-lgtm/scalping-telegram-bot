"""Quantower data bridge: ES/MES market data from the user's Quantower (Rithmic connection).

State (keep in sync with docs/07): code written; protocol tested end to end with the REAL bridge
source compiled against a test copy of the API and SYNTHETIC_TEST data; NOT yet tested on the
live feed. Only ``fluxes quantower recette`` on the user's PC can establish that.

* ``protocol``   strict parsing of the bridge lines (JSON, protocol v1);
* ``receiver``   asyncio TCP server bound to 127.0.0.1 only;
* ``recorder``   exact-bytes archive of the stream and its replay;
* ``acceptance`` the 8 live acceptance criteria (depth, MBP/MBO, timestamps, losses, disconnections);
* ``recette``    orchestration used by the command line.

The bridge itself (C#, ``bridges/quantower``) has no access to orders, positions or accounts.
"""
