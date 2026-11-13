package dev.zard.home

import android.app.Notification
import android.os.Handler
import android.os.Looper
import android.graphics.Bitmap
import android.graphics.Canvas
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import android.util.Base64
import java.io.ByteArrayOutputStream

class ZardNotificationListener : NotificationListenerService() {
    companion object {
        @Volatile private var current: ZardNotificationListener? = null
        internal fun dismiss(key: String): String = current?.requestDismissal(key) ?: "unavailable"
    }
    @Volatile private var connected = false
    private val checks = Handler(Looper.getMainLooper())
    private fun requestDismissal(key: String): String {
        if (!connected) return "unavailable"
        val expected = NotificationStore.snapshot().second.firstOrNull { it.key == key } ?: return "stale"
        val active = try { activeNotifications ?: return "unavailable" } catch (_: Exception) { return "failed" }
        val target = active.firstOrNull { it.key == key } ?: run {
            // This absence is verified against Android, not inferred from a request.
            NotificationStore.removed(key)
            return "stale"
        }
        if (!target.isClearable) {
            // Only hide locally after checking the current Android notification.
            return if (NotificationStore.hide(key, expected)) "hidden" else "unavailable"
        }
        if (!NotificationStore.requestDeletion(key)) return "unavailable"
        try { cancelNotification(key) } catch (_: Exception) {
            NotificationStore.deletionFailed(key); return "failed"
        }
        // One bounded verification, never a polling loop or optimistic removal.
        checks.postDelayed({
            if (connected && NotificationStore.deletionState(key) == "pending") {
                try {
                    val remaining = activeNotifications ?: throw IllegalStateException()
                    if (remaining.none { it.key == key }) NotificationStore.removed(key)
                    else NotificationStore.deletionFailed(key)
                } catch (_: Exception) { NotificationStore.deletionFailed(key) }
            }
        }, 1500)
        return "requested"
    }
    private fun disconnect() {
        connected = false
        checks.removeCallbacksAndMessages(null)
        if (current === this) { current = null; NotificationStore.disconnect() }
    }

    private fun entry(sbn: StatusBarNotification): NotificationEntry {
        val notification = sbn.notification
        val info = try { packageManager.getApplicationInfo(sbn.packageName, 0) } catch (_: Exception) { null }
        val appName = try { info?.let { packageManager.getApplicationLabel(it).toString() } ?: sbn.packageName }
            catch (_: Exception) { sbn.packageName }
        val icon = try {
            val appIcon = try { info?.let { packageManager.getApplicationIcon(it) } } catch (_: Exception) { null }
            val drawable = appIcon ?: notification.smallIcon?.loadDrawable(this)
            if (drawable == null) "" else {
                val bitmap = Bitmap.createBitmap(64, 64, Bitmap.Config.ARGB_8888)
                drawable.setBounds(0, 0, 64, 64); drawable.draw(Canvas(bitmap))
                val bytes = ByteArrayOutputStream()
                bitmap.compress(Bitmap.CompressFormat.PNG, 100, bytes); bitmap.recycle()
                "data:image/png;base64," + Base64.encodeToString(bytes.toByteArray(), Base64.NO_WRAP)
            }
        } catch (_: Exception) { "" }
        val title = notification.extras.getCharSequence(Notification.EXTRA_TITLE)?.toString().orEmpty().take(200)
        val text = (notification.extras.getCharSequence(Notification.EXTRA_TEXT)
            ?: notification.extras.getCharSequence(Notification.EXTRA_BIG_TEXT))?.toString().orEmpty().take(1000)
        return NotificationEntry(sbn.key, sbn.packageName, appName.take(200), title, text, sbn.postTime, icon, sbn.isClearable)
    }
    private fun read(sbn: StatusBarNotification): NotificationEntry? = try { entry(sbn) } catch (_: Exception) { null }
    override fun onListenerConnected() {
        super.onListenerConnected()
        current = this; connected = true
        try { NotificationStore.replace(activeNotifications.orEmpty().mapNotNull { read(it) }) }
        catch (_: Exception) { disconnect() }
    }
    override fun onNotificationPosted(sbn: StatusBarNotification) { read(sbn)?.let { NotificationStore.posted(it) } }
    override fun onNotificationRemoved(sbn: StatusBarNotification) { NotificationStore.removed(sbn.key) }
    override fun onListenerDisconnected() { disconnect(); super.onListenerDisconnected() }
    override fun onDestroy() { disconnect(); super.onDestroy() }
}
