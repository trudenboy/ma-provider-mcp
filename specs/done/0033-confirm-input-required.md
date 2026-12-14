---
id: "0033"
title: "Confirm policy on sessionless 2026-07-28 MCP clients"
size: M
status: done
priority: P1
effort_minutes: 20
feature_id:
---

## Problem Statement

Clients that negotiate the 2026-07-28 MCP protocol era have no back-channel for
server-initiated requests. Calling a Confirm-policy command or impersonating
another user there fails with a generic "requires confirmation" error even
though the client supports the multi-round `InputRequiredResult` exchange. For
impersonation the error also names an unrelated capability instead of
impersonation.

## Solution Summary

On 2026-07-28 connections, confirmation requests are returned as
`InputRequiredResult` with a boolean form elicitation and a sealed request state
that binds the command, caller, arguments and confirmation evidence. The client
answers in the next round, the adapter validates the echoed state, records the
audit outcome, and continues normal revalidation and execution. Handshake-era
clients keep using imperative `ctx.elicit()`, and impersonation-only prompts and
errors name impersonation explicitly.

## Acceptance Criteria

1. A Confirm-policy command on a 2026-07-28 connection returns an
   `InputRequiredResult` instead of a confirmation error, and does not execute.
2. A later round with an accepted boolean response and the matching request
   state executes the command exactly once and records `confirmation.accepted`.
3. A declined, cancelled or false response maps to `operation_cancelled`,
   records `confirmation.declined`, and never executes.
4. A response with missing or mismatched request state is not trusted and
   never executes the command.
5. Impersonation under an Allow policy also asks for confirmation through the
   same channel, with a prompt and unsupported-client error that name
   impersonation rather than an unrelated capability.
6. Legacy handshake-era clients continue to use `ctx.elicit()` unchanged.
7. The meta `call_tool` schema remains the command envelope schema and works
   end-to-end with the FastMCP 2026-07-28 client auto-answering elicitation.

## Test Plan

- Policy enforcement tests cover first-leg `InputRequiredResult`, accepted
  retry, declined retry, audit outcomes, request state binding, and the
  impersonation prompt.
- A legacy unsupported-client test verifies the impersonation-specific error.
- An end-to-end FastMCP in-memory Client test exercises the full multi-round
  round trip through `register_meta_discovery` and a real `DynamicAPIAdapter`.
- Existing confirmation, revocation, and audit tests remain green.

## Sequence Diagram

```mermaid
sequenceDiagram
    participant Client
    participant Tool as call_tool
    participant Adapter as DynamicAPIAdapter
    participant MA as MA command

    Client->>Tool: call Confirm-policy command
    Tool->>Adapter: authorize and preflight
    Adapter-->>Tool: InputRequiredResult(confirmation, request_state)
    Tool-->>Client: input_required
    Client->>Tool: retry with input_responses + request_state
    Tool->>Adapter: validate state and response
    alt accepted
        Adapter->>MA: revalidate and execute
        MA-->>Adapter: result
        Adapter-->>Client: bounded envelope
    else declined or cancelled
        Adapter-->>Client: operation_cancelled
    end
```
