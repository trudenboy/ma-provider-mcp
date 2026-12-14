---
id: "0035"
title: "Connect Wizard and setup flow onboarding UX"
size: M
status: done
priority: P0
effort_minutes: 30
feature_id:
---

## Problem Statement

Connecting an AI client through the Connect Wizard was a one-way flow: users
could not verify that a generated token and server were ready, could replace a
token by accident, and had to start over if the wizard timed out. The first
setup screen opened the wizard directly with no chance to choose a default
policy, client or public URL. The wizard also hid policy details, showed a flat
client list, gave no warning about plaintext tokens in project files, and left
plaintext credentials in project configuration files without guidance.

## Solution Summary

The setup flow now starts with an options form (default policy, optional client
and optional external URL), preselects the chosen client in the wizard, and
offers reopen, finish-now or manual instructions after a 30-minute timeout.
The wizard adds a structured connection check (access token plus MCP server
readiness), explicit confirmation before replacing or revoking a token, a
client token revoke action, searchable grouped client selection, policy
explanations with effective capabilities, plaintext-token warnings, OAuth
metadata guidance for clients without OAuth support, ingress URL hints, and
accessible loading/error states.

## Acceptance Criteria

1. Setup opens an options form first and passes its policy/URL answers into
   setup options and its client choice into the wizard URL fragment.
2. A 30-minute wizard timeout offers reopen, skip and manual-instructions
   actions; setup never aborts with a generic wizard error when it can offer
   an action.
3. The wizard can verify a minted token and server readiness through a
   structured check endpoint and renders pass/fail details with retry.
4. Replacing or revoking a client token requires explicit confirmation, and
   revoke removes only the selected client's tokens for the active user.
5. The wizard explains the default policy and effective capabilities, groups
   and searches clients, warns about plaintext project files, reports network
   failures, exposes keyboard/focus/ARIA semantics, and documents the static
   bearer fallback alongside RFC 9728 metadata.
6. Connection check and revoke endpoints enforce the same origin, scheme and
   authenticated-session safeguards as token minting.

## Test Plan

- `tests/test_setup_flow.py` covers options submission, setup options,
  callback completion, timeout skip/manual/reopen and client preselection.
- `tests/test_connect_wizard.py` covers connection check pass/fail, revoke,
  policy details, existing-client indicators, action fragment propagation,
  route registration and page accessibility/security guidance.
- Manual verification: run a fresh provider setup, generate a token, see the
  connection check pass, reopen/revoke it and verify the client token list in
  Music Assistant.

## Sequence Diagram

```mermaid
sequenceDiagram
    participant User
    participant Setup as MA Setup Flow
    participant Wizard as Connect Wizard
    participant Auth as MA Auth
    User->>Setup: Start provider setup
    Setup->>User: Options form (client, policy, URL)
    User->>Setup: Submit options
    Setup->>Wizard: Open with bootstrap, callback and client
    User->>Wizard: Generate connection details
    Wizard->>Auth: Mint per-client long-lived token
    Wizard->>Wizard: Check token and server readiness
    Wizard-->>User: Show snippet and check results
    User->>Wizard: Confirm Re-generate / Revoke
    Wizard->>Auth: Replace or revoke matching client token
    User->>Wizard: Setup callback after configuration
    Wizard->>Setup: Signal setup complete
    Setup-->>User: Finish setup
```
