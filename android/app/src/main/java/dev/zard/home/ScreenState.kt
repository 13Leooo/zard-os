package dev.zard.home

/** Temporary screen selection only; no preferences, overlays or app data. */
internal class ScreenState(savedScreen: String?, launchedFromHome: Boolean) {
    private val restorable = setOf("home", "apps", "settings", "lock", "notifications", "recents")

    // WebView bridge calls arrive on its own thread; Android saves on the UI thread.
    @Volatile var screen: String = savedScreen?.takeIf { it in restorable }
        ?: if (launchedFromHome) "home" else "lock"
        private set

    fun onScreenChanged(value: String) {
        if (value in restorable) screen = value
        // The editor saves edits immediately and has no temporary draft to restore.
        else if (value == "dock-editor") screen = "home"
    }

    fun onHomeIntent() { screen = "home" }
}
