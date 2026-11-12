package dev.zard.home

import org.junit.Assert.*
import org.junit.After
import org.junit.Before
import org.junit.Test

class NotificationStoreTest {
    @Before fun reset() { NotificationStore.disconnect() }
    @After fun clear() { NotificationStore.disconnect() }
    private fun item(key: String, time: Long, text: String = "body") =
        NotificationEntry(key, "test", "Test", "title", text, time, "")
    @Test fun activeSnapshotIsSortedAndUpdatedWithoutDuplicates() {
        NotificationStore.replace(listOf(item("old", 1), item("new", 2)))
        assertEquals(listOf("new", "old"), NotificationStore.snapshot().second.map { it.key })
        NotificationStore.posted(item("old", 3, "updated"))
        assertEquals(listOf("old", "new"), NotificationStore.snapshot().second.map { it.key })
        assertEquals("updated", NotificationStore.snapshot().second.first().text)
        NotificationStore.removed("old")
        assertEquals(listOf("new"), NotificationStore.snapshot().second.map { it.key })
    }
    @Test fun disconnectClearsSensitiveDataAndIgnoresLatePosts() {
        NotificationStore.replace(listOf(item("a", 1)))
        NotificationStore.disconnect(); NotificationStore.posted(item("late", 2))
        assertFalse(NotificationStore.snapshot().first)
        assertTrue(NotificationStore.snapshot().second.isEmpty())
        NotificationStore.replace(listOf(item("current", 3)))
        assertEquals("current", NotificationStore.snapshot().second.single().key)
    }
    @Test fun observersAreRemovedAndRepeatedDisconnectIsSilent() {
        var updates = 0
        val listener = { updates++; Unit }
        NotificationStore.observe(listener)
        NotificationStore.disconnect(); assertEquals(0, updates)
        NotificationStore.replace(emptyList()); assertEquals(1, updates)
        NotificationStore.disconnect(); assertEquals(2, updates)
        NotificationStore.unobserve(listener)
        NotificationStore.replace(emptyList()); assertEquals(2, updates)
    }
    @Test fun notificationScreenRestoresAndHomeStillOverridesIt() {
        val state = ScreenState("notifications", true)
        assertEquals("notifications", state.screen)
        state.onHomeIntent(); assertEquals("home", state.screen)
    }
}
