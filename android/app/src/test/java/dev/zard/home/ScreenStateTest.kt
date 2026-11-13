package dev.zard.home

import org.junit.Assert.assertEquals
import org.junit.Test

/** JVM tests of the selection policy used by Activity Bundle save/restore.
 * Android/WebView lifecycle dispatch itself still requires device validation.
 */
class ScreenStateTest {
    @Test fun fourScreensSurviveAStateRoundTripWithEitherOriginalIntent() {
        for (originalHome in listOf(false, true)) {
            for (screen in listOf("home", "settings", "apps", "lock")) {
                val original = ScreenState(null, originalHome)
                original.onScreenChanged(screen)
                val recreated = ScreenState(original.screen, originalHome)
                assertEquals(screen, recreated.screen)
            }
        }
    }

    @Test fun absentOrInvalidSavedDataUsesTheExistingInitialScreen() {
        for (saved in listOf(null, "", "invalid", "<script>alert(1)</script>", "dock-editor")) {
            assertEquals("lock", ScreenState(saved, false).screen)
            assertEquals("home", ScreenState(saved, true).screen)
        }
    }

    @Test fun newHomeIntentOverridesEveryRestoredScreenAndIsWhatGetsSaved() {
        for (screen in listOf("home", "settings", "apps", "lock")) {
            val state = ScreenState(screen, true)
            state.onHomeIntent()
            assertEquals("home", state.screen)
            assertEquals("home", ScreenState(state.screen, true).screen)
        }
    }

    @Test fun unexpectedBridgeValuesDoNotReplaceAValidSelection() {
        val state = ScreenState("settings", false)
        state.onScreenChanged("unknown")
        assertEquals("settings", state.screen)
        state.onScreenChanged("dock-editor")
        assertEquals("home", state.screen)
        state.onScreenChanged("lock")
        assertEquals("lock", state.screen)
    }
}
