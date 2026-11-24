package dev.zard.home

/**
 * In-memory Recents ordering logic. Android persistence and launch validation belong to
 * the caller; this model never controls Android tasks or processes.
 */
internal class RecentLaunches(private val limit: Int = 20) {
    internal data class Entry(val component: String, val launchedAt: Long)

    private val entries = mutableListOf<Entry>()

    init { require(limit > 0) }

    @Synchronized fun snapshot(): List<Entry> = entries.toList()

    @Synchronized fun record(component: String, launchedAt: Long): Boolean {
        if (!valid(component) || launchedAt < 0) return false
        entries.removeAll { it.component == component }
        entries.add(0, Entry(component, launchedAt))
        if (entries.size > limit) entries.subList(limit, entries.size).clear()
        return true
    }

    @Synchronized fun restore(saved: Iterable<Entry>) {
        entries.clear()
        saved.filter { valid(it.component) && it.launchedAt >= 0 }
            .sortedByDescending { it.launchedAt }
            .distinctBy { it.component }
            .take(limit)
            .forEach(entries::add)
    }

    @Synchronized fun remove(component: String): Boolean = entries.removeAll { it.component == component }

    @Synchronized fun clear() = entries.clear()

    @Synchronized fun prune(isLaunchable: (String) -> Boolean) {
        entries.removeAll { !isLaunchable(it.component) }
    }

    private fun valid(component: String): Boolean {
        if (component.length !in 3..512 || component.any(Char::isWhitespace)) return false
        val slash = component.indexOf('/')
        return slash > 0 && slash < component.lastIndex &&
            component.indexOf('/', slash + 1) == -1
    }
}
