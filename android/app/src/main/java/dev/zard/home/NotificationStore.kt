package dev.zard.home

internal data class NotificationEntry(
    val key: String, val packageName: String, val appName: String,
    val title: String, val text: String, val postTime: Long, val icon: String
)

/** Process memory only. No notification history, preferences or logging. */
internal object NotificationStore {
    private val entries = mutableMapOf<String, NotificationEntry>()
    private val observers = mutableSetOf<() -> Unit>()
    private var connected = false
    @Synchronized fun snapshot(): Pair<Boolean, List<NotificationEntry>> =
        connected to entries.values.sortedWith(compareByDescending<NotificationEntry> { it.postTime }.thenBy { it.key })
    @Synchronized fun observe(observer: () -> Unit) { observers.add(observer) }
    @Synchronized fun unobserve(observer: () -> Unit) { observers.remove(observer) }
    private fun changed(change: () -> Unit) {
        val callbacks = synchronized(this) { change(); observers.toList() }
        callbacks.forEach { it() }
    }
    fun replace(values: List<NotificationEntry>) = changed {
        entries.clear(); values.forEach { entries[it.key] = it }; connected = true
    }
    fun posted(value: NotificationEntry) = changed { if (connected) entries[value.key] = value }
    fun removed(key: String) = changed { entries.remove(key) }
    fun disconnect() {
        val callbacks = synchronized(this) {
            if (!connected && entries.isEmpty()) return
            entries.clear(); connected = false; observers.toList()
        }
        callbacks.forEach { it() }
    }
}
