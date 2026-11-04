"""Embedding agent: picks the encoder, and so the index, for each photo.

Proposal section 3, item 1 (p2). It runs on every query, so it must be a small classifier over a
cheap embedding, never an LLM or VLM call.

Deferred on 2026-11-03: there is one index, so there is nothing to choose between. It returns only
if the encoder comparison does (decision record, row 18).
"""
