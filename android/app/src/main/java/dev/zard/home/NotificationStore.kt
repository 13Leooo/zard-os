package dev.zard.home

internal data class NotificationEntry(
    val key: String, val packageName: String, val appName: String,
    val title: String, val text: String, val postTime: Long, val icon: String, val clearable: Boolean = true
)

/** Process memory only. No notification history, preferences or logging. */
internal object NotificationStore {
    private val entries = mutableMapOf<String, NotificationEntry>()
    private val hidden = mutableSetOf<String>()
    private val deletions = mutableMapOf<String, String>()
    private val observers = mutableSetOf<() -> Unit>()
    private var connected = false
    @Synchronized fun snapshot(): Pair<Boolean, List<NotificationEntry>> =
        connected to entries.values.filter { it.key !in hidden }.sortedWith(compareByDescending<NotificationEntry> { it.postTime }.thenBy { it.key })
    fun hide(key: String, expected: NotificationEntry? = null): Boolean {
        val callbacks = synchronized(this) {
            if (!connected || entries[key]?.clearable != false || key in hidden
                || (expected != null && entries[key] !== expected)) return false
            hidden.add(key); deletions.remove(key); observers.toList()
        }
        callbacks.forEach { it() }; return true
    }
    @Synchronized fun deletionState(key: String): String = deletions[key].orEmpty()
    fun requestDeletion(key: String): Boolean {
        val callbacks = synchronized(this) {
            if (!connected || entries[key]?.clearable != true || deletions[key] == "pending") return false
            deletions[key] = "pending"; observers.toList()
        }
        callbacks.forEach { it() }; return true
    }
    fun deletionFailed(key: String) = changed {
        if (entries.containsKey(key)) deletions[key] = "failed" else deletions.remove(key)
    }
    @Synchronized fun observe(observer: () -> Unit) { observers.add(observer) }
    @Synchronized fun unobserve(observer: () -> Unit) { observers.remove(observer) }
    private fun changed(change: () -> Unit) {
        val callbacks = synchronized(this) { change(); observers.toList() }
        callbacks.forEach { it() }
    }
    fun replace(values: List<NotificationEntry>) = changed {
        entries.clear(); values.forEach { entries[it.key] = it }; deletions.keys.retainAll(entries.keys); hidden.clear(); connected = true
    }
    fun posted(value: NotificationEntry) = changed { if (connected) entries[value.key] = value }
    fun removed(key: String) = changed { entries.remove(key); deletions.remove(key); hidden.remove(key) }
    fun disconnect() {
        val callbacks = synchronized(this) {
            if (!connected && entries.isEmpty()) return
            entries.clear(); deletions.clear(); hidden.clear(); connected = false; observers.toList()
        }
        callbacks.forEach { it() }
    }
}
