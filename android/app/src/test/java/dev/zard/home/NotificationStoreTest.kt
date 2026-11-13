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
    @Test fun deletionRequestsKeepRowsUntilConfirmedAndFailuresAreRetryable() {
        NotificationStore.replace(listOf(item("a", 1), item("b", 2)))
        assertTrue(NotificationStore.requestDeletion("a"))
        assertEquals("pending", NotificationStore.deletionState("a"))
        assertEquals(2, NotificationStore.snapshot().second.size)
        assertFalse(NotificationStore.requestDeletion("a"))
        NotificationStore.deletionFailed("a")
        assertEquals("failed", NotificationStore.deletionState("a"))
        assertEquals(2, NotificationStore.snapshot().second.size)
        assertTrue(NotificationStore.requestDeletion("a"))
        NotificationStore.removed("a")
        assertEquals(listOf("b"), NotificationStore.snapshot().second.map { it.key })
        assertEquals("", NotificationStore.deletionState("a"))
    }
    @Test fun staleNonClearableAndDisconnectedKeysCannotBeRequested() {
        val fixed = item("fixed", 1).copy(clearable = false)
        NotificationStore.replace(listOf(fixed, item("a", 2)))
        assertFalse(NotificationStore.requestDeletion("missing"))
        assertFalse(NotificationStore.requestDeletion("fixed"))
        assertTrue(NotificationStore.requestDeletion("a"))
        NotificationStore.disconnect()
        assertEquals("", NotificationStore.deletionState("a"))
        assertFalse(NotificationStore.requestDeletion("a"))
    }
    @Test fun verifiedSnapshotAbsenceClearsPendingOnlyForRemovedKeys() {
        NotificationStore.replace(listOf(item("a", 1), item("b", 2)))
        NotificationStore.requestDeletion("a")
        NotificationStore.replace(listOf(item("b", 2)))
        assertEquals("", NotificationStore.deletionState("a"))
        assertEquals(listOf("b"), NotificationStore.snapshot().second.map { it.key })
    }

    @Test fun hiddenNotificationsStayInMemoryAcrossUpdatesButNotRemovalAndRecreation() {
        val media = item("media", 1).copy(clearable = false)
        NotificationStore.replace(listOf(media, item("normal", 2)))
        assertTrue(NotificationStore.hide("media"))
        assertFalse(NotificationStore.hide("media"))
        assertFalse(NotificationStore.hide("normal"))
        assertFalse(NotificationStore.hide("missing"))
        assertEquals(listOf("normal"), NotificationStore.snapshot().second.map { it.key })
        NotificationStore.posted(media.copy(text = "next track", postTime = 3))
        assertEquals(listOf("normal"), NotificationStore.snapshot().second.map { it.key })
        NotificationStore.removed("media")
        NotificationStore.posted(media.copy(postTime = 4))
        assertEquals(listOf("media", "normal"), NotificationStore.snapshot().second.map { it.key })
    }
    @Test fun staleHideOperationCannotHideARecreatedKey() {
        val old = item("media", 1).copy(clearable = false)
        NotificationStore.replace(listOf(old))
        NotificationStore.removed("media")
        val fresh = old.copy()
        NotificationStore.posted(fresh)
        assertFalse(NotificationStore.hide("media", old))
        assertEquals(1, NotificationStore.snapshot().second.size)
        assertTrue(NotificationStore.hide("media", fresh))
    }
    @Test fun reconnectAndAccessRevocationResetHiddenState() {
        val media = item("media", 1).copy(clearable = false)
        NotificationStore.replace(listOf(media))
        NotificationStore.hide("media")
        NotificationStore.replace(listOf(media))
        assertEquals(1, NotificationStore.snapshot().second.size)
        NotificationStore.hide("media")
        NotificationStore.disconnect()
        assertFalse(NotificationStore.hide("media"))
        NotificationStore.replace(listOf(media))
        assertEquals(1, NotificationStore.snapshot().second.size)
    }
    @Test fun mixedManagementKeepsFailedNormalNotifications() {
        val media = item("media", 3).copy(clearable = false)
        NotificationStore.replace(listOf(media, item("ok", 1), item("fail", 2)))
        assertTrue(NotificationStore.hide("media"))
        assertTrue(NotificationStore.requestDeletion("ok"))
        assertTrue(NotificationStore.requestDeletion("fail"))
        NotificationStore.removed("ok")
        NotificationStore.deletionFailed("fail")
        assertEquals(listOf("fail"), NotificationStore.snapshot().second.map { it.key })
        assertEquals("failed", NotificationStore.deletionState("fail"))
    }

}
