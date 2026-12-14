---
id: "0036"
title: "Readable policy and provider settings UX"
size: S
status: done
priority: P0
effort_minutes: 15
feature_id:
---

## Problem Statement

Provider settings exposed 26 capabilities per token as raw capability keys,
gave no explanation of policy profiles or the active policy, showed no runtime
or token status, offered an unsupported audience-enforcement toggle, and let
authentication be disabled without a strong warning. The settings action also
opened the legacy wizard instead of the ingress-aware Provider Page when one
was available.

## Solution Summary

The settings status card reports the endpoint, runtime state, active MCP token
count and default policy. Each capability entry has a human-readable label and
description, mode options explain Deny/Allow/Confirm, policy profiles have
descriptions and a current-profile summary, and bulk actions reset custom
capability modes or token overrides. Unsupported audience enforcement is
hidden, disabling authentication is marked destructive, and the settings
onboarding action prefers the ingress-aware Provider Page URL with a legacy
fallback.

## Acceptance Criteria

1. Provider settings show endpoint, runtime status, active token count and
   default policy in the status card.
2. Each capability entry shows a friendly label, description and explained
   Deny/Allow/Confirm options; profile options describe their rights.
3. A policy summary explains the active default profile and the selected
   profile is refreshed from stored config.
4. Bulk reset actions persist only matching custom capability modes or token
   selector overrides and report their outcome.
5. `enforce_audience` is hidden and `require_auth` is destructive with clearer
   warning text; Open Connect Wizard uses the Provider Page when available.

## Test Plan

- `tests/test_config_entries.py` covers status card content, capability
  labels/descriptions/options, policy summary, guardrails and reset selection.
- `tests/test_config_lifecycle.py` covers bulk action persistence and the
  Provider Page action URL with legacy fallback.
- `tests/test_policy_config.py` and `tests/test_strings_json.py` remain green
  for the v2 policy schema and translation drift guard.
