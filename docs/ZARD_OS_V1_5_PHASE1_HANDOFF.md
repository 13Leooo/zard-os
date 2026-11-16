# Zard OS v1.5 — Phase 1 implementation handoff

Authoritative scope: [ZARD_OS_V1_5_SPEC.md](ZARD_OS_V1_5_SPEC.md). Do not implement Widgets yet. Do not merge.

## Phase 1 deliverables
1. Inspect current Android bridge, app launcher, app identifiers, WebView event handling, existing swipe interactions, and persistent state patterns. Preserve all existing contracts.
2. Add a small local Recents repository (max 20 distinct launchable activities; identifier + last launch timestamp only). Record successful Zard-initiated launches, not merely taps or failed launches. Keep ordering newest-first; re-launch moves to top. Validate and prune removed apps.
3. Provide a narrow native/WebView bridge to list history, open via existing validated launcher, remove one, and clear all. Never use killBackgroundProcesses, removeTask, UsageStats, QUERY_ALL_PACKAGES, or accessibility APIs.
4. Add a compact vertical Recents UI matching approved specification. Home left swipe opens; right swipe or Back closes; vertical list scroll must not trigger navigation. No overlap with Edge Dock, Quick Ring, notification interactions, widgets or Android system navigation. Include explicit text that deleting Zard history does not close apps.
5. Add tests for ordering, 20-item cap, deduplication, persistence, removal, invalid app identifiers, failure states, gestures and v1.4 regressions. Run existing tests, Android Gradle build/lint/unit tests and report results honestly.
6. Prepare a draft PR; keep main untouched. User must separately approve merge.

## Implementation notes
- Do not assume WebView can list Android's actual system tasks or display app screenshots.
- Handle upgrades without clearing Edge Dock, Smart Settings or other SharedPreferences.
- Prefer existing icon/label retrieval and existing app launch validation rather than a new unbounded package query.
- Android back handling must preserve preexisting screen transitions.
- Confirm that GitHub Actions triggers on PR changes to android/** and that signing/versionCode remain intact.

## Phase 1 acceptance evidence
Provide changed files, automated test commands/results, UI screenshots if available, Android-specific caveats, and a Galaxy S22 Ultra manual test checklist. Phase 1 is not accepted until user review; device checks remain pending until run on device.
