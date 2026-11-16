# Zard OS v1.5 — Approved Specification (Draft 1.2)

Status: APPROVED by project owner, 2026-11-16. Implementation not yet started. Do not expand scope without approval. Merge to main requires separate explicit approval.

## Objective
Improve home usability with Zard Recents and Zard Widgets while preserving v1.4. No Zard Camera, bottom six-app dock, Orbit, system task killing, widget resizing, or unrelated UI redesign.

## Zard Recents
- Open from home by swiping left; return by swiping right or Back.
- Compact vertical cards, vertically scrollable, latest launched first, maximum 20 unique apps. Re-launch moves app to top.
- Show installed app icon and label; tap card to launch via existing validated app-launch path.
- Individual remove via X, all-history removal via clearly labeled button; these delete **only Zard's stored launch history**, never Android tasks/processes. Make this limitation visible in UI.
- Store only activity/app identifier and last-launched timestamp locally. Do not store thumbnails or screenshots. Handle uninstalled/unlaunchable apps and empty state gracefully.
- Swipes must not interfere with Edge Dock, widgets, Quick Ring, Android system gestures, or scrolling.

## Zard Widgets
- Built-in widgets: clock and battery, using existing data sources where practical.
- Support third-party Android AppWidgets through AppWidgetHost/AppWidgetManager and Android-approved binding/configuration flows. Do not bypass permission/confirmation screens.
- Long-press empty home space opens widget picker. Long-press a widget to enter edit/drag; remove in edit mode.
- Free positioning within usable home bounds, no overlaps with each other or protected existing UI/gesture areas. Persist placements across process restart and reboot; adapt to rotation.
- No resizing in v1.5. If provider minimum size cannot fit, explain rather than silently clip.
- Cancelled or failed binding/configuration must clean up allocated IDs and not leave placeholders. Correctly manage host lifecycle and remove widgets for uninstalled providers.
- Third-party widgets retain their own styling and interactions. Existing home WebView must remain responsive, with native widget touch handling and layering validated on device.

## Protection and privacy
- Preserve Zard Flow 2.0, Edge Dock, Quick Ring, Smart Settings, notifications, lock/volume, app list/search, and fixed APK signing/upgrades.
- Persist widget placement/host IDs and Recents locally; no new internet or unnecessary storage permissions. Failures must be visible and must not claim success.
- Android system Recents cannot be replaced by a normal launcher. The Zard Recents history is not a true task switcher.

## Implementation order
1. Recents recording, vertical list, gestures, removal, persistence, and tests.
2. Built-in clock/battery widgets, drag/free placement, persistence, tests.
3. Android AppWidget picker, host, bind/configure lifecycle, native/WebView layering, tests.
4. Regression CI and Galaxy S22 Ultra manual acceptance.

## Acceptance criteria (all required)
- Left-swipe opens Recents, Back/right-swipe closes it; vertical scrolling and launch work.
- Per-item and all-history deletion work without killing Android tasks.
- Built-in clock/battery render and can be moved/removed.
- A third-party widget can be added, displayed, updated, removed, and restored; cancel/failure cleans up.
- Free placements survive restart and rotate safely, without blocking protected controls.
- Existing v1.4 behavior is preserved; automated checks pass and Galaxy S22 Ultra device testing passes.
- No PR merge until the project owner separately approves it.

## Engineering clarification to resolve during implementation (not feature additions)
Define robust coordinate ownership and hit-testing between WebView and native AppWidgetHostView. Choose a collision-resolution policy consistent with free placement, and document any Android provider limitations before acceptance.
