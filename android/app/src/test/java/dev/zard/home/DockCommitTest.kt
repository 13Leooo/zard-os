package dev.zard.home

import org.junit.Assert.*
import org.junit.Test

/** Exercise failure rollback, including commit's in-memory update before returning false. */
class DockCommitTest {
    @Test fun successfulWriteDoesNotRollBack() {
        val writes = mutableListOf<String?>()
        assertTrue(commitDockValue("{broken", "[]") { writes.add(it); true })
        assertEquals(listOf("[]"), writes)
    }

    @Test fun failedResetRestoresCorruptValueInMemory() {
        var value: String? = "{broken"
        val writes = mutableListOf<String?>()
        assertFalse(commitDockValue(value, "[]") {
            value = it
            writes.add(it)
            it != "[]"
        })
        assertEquals("{broken", value)
        assertEquals(listOf("[]", "{broken"), writes)
    }

    @Test fun failedWritePreservesAnOriginallyAbsentKey() {
        var value: String? = null
        assertFalse(commitDockValue(null, "[]") { value = it; false })
        assertNull(value)
    }

    @Test fun exceptionsAndFailedRollbackNeverReportSuccess() {
        var value: String? = "old"
        assertFalse(commitDockValue(value, "[]") {
            value = it
            if (it == "[]") throw IllegalStateException("write failed")
            false
        })
        assertEquals("old", value)
    }
}
