"""Rithmic adapter (Phase 3). Status: BLOCKED_PENDING_AUTHORIZATION - NOT IMPLEMENTED.

Only the gateway CONTRACT and the outbound guard exist. No connection code will be written
before (1) the permitted method is confirmed in writing (Apex API access on the user ID, and
Rithmic's conditions for a custom application: R|Protocol dev kit, conformance for
production systems), and (2) the official message definitions are obtained from Rithmic.
Credentials stay on the user's PC (.env); they are never sent to a cloud session or a chat.
"""
