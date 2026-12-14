---
id: "0034"
title: "Discoverable playlist search alias"
size: S
status: done
priority: P2
effort_minutes: 5
feature_id:
---

## Problem Statement

An agent asked to play a library playlist had no obvious search entry point and
had to paginate the full playlist listing, while tracks, albums and artists
were discoverable by their legacy search names.

## Solution Summary

Register `library_search_playlists` as a search alias of the canonical
`music/search` command. The canonical command already searches playlists when
`media_types` includes `playlist`, so this exposes the capability to tool
discovery without adding a second executable tool.

## Acceptance Criteria

1. Searching the tool catalog for `library_search_playlists` or playlist
   search terms surfaces `ma_api:music/search`.
2. `ma_api:music/search` accepts `playlist` in `media_types` and returns
   matching playlists.
3. The alias is search metadata only and never dispatches a legacy tool.
4. Existing track, album and artist search aliases remain unchanged.
5. The canonical profile mapping baseline test covers the new alias.

## Test Plan

- `tests/test_command_parity.py` baseline and alias assertions cover the new
  mapping and profile search metadata.
- Existing `music/search` schema and dynamic catalog tests cover media type
  and compact response behavior.
