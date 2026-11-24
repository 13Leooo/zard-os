package dev.zard.home

import org.junit.Assert.*
import org.junit.Test

class RecentLaunchesTest {
    @Test fun newestFirstAndDeduplicated() {
        val history = RecentLaunches()
        assertTrue(history.record("one/.Main", 1))
        assertTrue(history.record("two/.Main", 2))
        assertTrue(history.record("one/.Main", 3))
        assertEquals(listOf("one/.Main", "two/.Main"), history.snapshot().map { it.component })
        assertEquals(3L, history.snapshot().first().launchedAt)
    }

    @Test fun capAndRemoval() {
        val history = RecentLaunches(2)
        history.record("one/.Main", 1)
        history.record("two/.Main", 2)
        history.record("three/.Main", 3)
        assertEquals(listOf("three/.Main", "two/.Main"), history.snapshot().map { it.component })
        assertTrue(history.remove("two/.Main"))
        history.clear()
        assertTrue(history.snapshot().isEmpty())
    }

    @Test fun invalidAndUninstalled() {
        val history = RecentLaunches()
        assertFalse(history.record("", 1))
        assertFalse(history.record("bad component/.Main", 1))
        assertFalse(history.record("one/.Main", -1))
        history.restore(listOf(
            RecentLaunches.Entry("one/.Main", 2),
            RecentLaunches.Entry("two/.Main", 3),
            RecentLaunches.Entry("one/.Main", 1)
        ))
        assertEquals(listOf("two/.Main", "one/.Main"), history.snapshot().map { it.component })
        history.prune { it != "two/.Main" }
        assertEquals(listOf("one/.Main"), history.snapshot().map { it.component })
    }
}
