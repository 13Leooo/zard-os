package dev.zard.home

import android.app.KeyguardManager
import android.app.Activity
import android.Manifest
import android.content.pm.PackageManager
import android.hardware.camera2.CameraManager
import android.app.NotificationManager
import android.app.AlertDialog
import android.app.admin.DevicePolicyManager
import android.content.ComponentName
import android.content.Intent
import android.content.res.Configuration
import android.database.ContentObserver
import android.os.Handler
import android.os.Looper
import android.provider.Settings
import android.media.AudioManager
import android.os.BatteryManager
import android.graphics.Bitmap
import android.graphics.Canvas
import android.util.Base64
import java.io.ByteArrayOutputStream
import android.os.Bundle
import android.os.Build
import android.view.View
import android.view.ActionMode
import android.view.WindowInsets
import android.view.WindowManager
import android.webkit.JavascriptInterface
import android.webkit.WebResourceRequest
import android.webkit.WebResourceResponse
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Toast
import android.widget.FrameLayout
import android.window.OnBackInvokedDispatcher
import androidx.webkit.WebViewAssetLoader
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayInputStream
import kotlin.math.roundToInt

// SharedPreferences.commit(false) may still replace the in-memory value.
// Restore it on failure so a failed reset does not appear as an empty saved Dock.
internal fun commitDockValue(previous: String?, next: String, write: (String?) -> Boolean): Boolean {
    val saved = try { write(next) } catch (_: Exception) { false }
    if (!saved) {
        try { write(previous) } catch (_: Exception) { /* Still report the original failure. */ }
    }
    return saved
}

class MainActivity : Activity() {
    private companion object {
        const val SCREEN_STATE_KEY = "zard.currentScreen"
    }
    private lateinit var screenState: ScreenState
    private var pageReady = false
    private var torchCameraId: String? = null
    private var torchEnabled = false
    private lateinit var webView: WebView
    private val audio by lazy { getSystemService(AudioManager::class.java) }
    private val policy by lazy { getSystemService(DevicePolicyManager::class.java) }
    private val admin by lazy { ComponentName(this, LockAdminReceiver::class.java) }

    private var notificationsObserved = false
    private val notificationUpdate = Runnable {
        if (notificationsObserved && pageReady) webView.evaluateJavascript("window.refreshNotifications?.()", null)
    }
    private val notificationObserver: () -> Unit = {
        runOnUiThread {
            if (::webView.isInitialized) {
                webView.removeCallbacks(notificationUpdate)
                webView.post(notificationUpdate)
            }
        }
    }
    private fun notificationAccess(): Boolean {
        val component = ComponentName(this, ZardNotificationListener::class.java)
        return try {
            if (Build.VERSION.SDK_INT >= 27) getSystemService(NotificationManager::class.java)
                .isNotificationListenerAccessGranted(component)
            else Settings.Secure.getString(contentResolver, "enabled_notification_listeners").orEmpty()
                .split(':').any { ComponentName.unflattenFromString(it) == component }
        } catch (_: Exception) { false }
    }

    private var volumeObserverRegistered = false
    private var lastMediaVolume: Pair<Int, Int>? = null
    private val volumeObserver = object : ContentObserver(Handler(Looper.getMainLooper())) {
        override fun onChange(selfChange: Boolean) {
            if (volumeObserverRegistered) refreshMediaVolume()
        }
    }

    private fun mediaVolume() = audio.getStreamVolume(AudioManager.STREAM_MUSIC) to
        audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC)

    private fun refreshMediaVolume() {
        val current = mediaVolume()
        if (current == lastMediaVolume) return
        lastMediaVolume = current
        // A volume update must not rebuild the app list or Edge Dock.
        if (::webView.isInitialized) webView.evaluateJavascript("window.refreshAndroidVolume?.()", null)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val savedScreen = try { savedInstanceState?.getString(SCREEN_STATE_KEY) }
            catch (_: RuntimeException) { null }
        screenState = ScreenState(savedScreen, intent.hasCategory(Intent.CATEGORY_HOME))
        window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_LAYOUT_STABLE or
            View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN or View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
        volumeControlStream = AudioManager.STREAM_MUSIC
        // Quick Ring owns long-press on home; keep selection elsewhere unchanged.
        webView = object : WebView(this) {
            override fun startActionMode(callback: ActionMode.Callback?): ActionMode? {
                if (screenState.screen == "home") return null
                return super.startActionMode(callback)
            }
            override fun startActionMode(callback: ActionMode.Callback?, type: Int): ActionMode? {
                if (screenState.screen == "home") return null
                return super.startActionMode(callback, type)
            }
        }
        // Keep the initial HTML lock screen hidden until the selected screen is ready.
        webView.visibility = View.INVISIBLE
        webView.setBackgroundColor(android.graphics.Color.BLACK)
        val content = FrameLayout(this).apply {
            addView(webView, FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT, FrameLayout.LayoutParams.MATCH_PARENT))
        }
        setContentView(content)
        // Keep content outside status/navigation bars, including targetSdk 35 edge-to-edge devices.
        content.setOnApplyWindowInsetsListener { view, insets ->
            if (Build.VERSION.SDK_INT >= 30) {
                val safe = insets.getInsetsIgnoringVisibility(
                    WindowInsets.Type.systemBars() or WindowInsets.Type.displayCutout())
                view.setPadding(safe.left, safe.top, safe.right, safe.bottom)
            } else if (Build.VERSION.SDK_INT >= 28) {
                val cutout = insets.displayCutout
                view.setPadding(
                    maxOf(insets.systemWindowInsetLeft, cutout?.safeInsetLeft ?: 0),
                    maxOf(insets.systemWindowInsetTop, cutout?.safeInsetTop ?: 0),
                    maxOf(insets.systemWindowInsetRight, cutout?.safeInsetRight ?: 0),
                    maxOf(insets.systemWindowInsetBottom, cutout?.safeInsetBottom ?: 0))
            } else {
                view.setPadding(insets.systemWindowInsetLeft, insets.systemWindowInsetTop,
                    insets.systemWindowInsetRight, insets.systemWindowInsetBottom)
            }
            insets
        }
        content.requestApplyInsets()
        val loader = WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", WebViewAssetLoader.AssetsPathHandler(this)).build()
        webView.settings.apply {
            javaScriptEnabled = true // Only bundled, local UI uses the narrowly scoped bridge.
            allowFileAccess = false
            allowContentAccess = false
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            javaScriptCanOpenWindowsAutomatically = false
            setSupportMultipleWindows(false)
            domStorageEnabled = false
        }
        webView.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest) = true

            override fun shouldInterceptRequest(view: WebView, request: WebResourceRequest): WebResourceResponse {
                val uri = request.url
                val allowed = setOf("index.html", "style.css", "app.js", "android.css", "android.js", "dock.js", "notifications.js", "notifications.css", "quick-ring.js", "quick-ring.css", "recents.js", "recents.css")
                if (uri.scheme == "https" && uri.host == "appassets.androidplatform.net" &&
                    uri.path?.removePrefix("/assets/ui/") in allowed && request.method == "GET") {
                    loader.shouldInterceptRequest(uri)?.let { return it }
                }
                return WebResourceResponse("text/plain", "UTF-8", 403, "Forbidden", emptyMap(),
                    ByteArrayInputStream(ByteArray(0)))
            }

            override fun onPageFinished(view: WebView, url: String) {
                pageReady = true
                refreshState()
                view.evaluateJavascript("window.refreshNotifications?.()", null)
                view.evaluateJavascript("restoreScreen(${JSONObject.quote(screenState.screen)}); setSideOpen(false)") {
                    view.visibility = View.VISIBLE
                    skipRedundantLockIfAuthenticated()
                }
            }
        }
        webView.addJavascriptInterface(NativeBridge(), "ZardAndroid")
        webView.loadUrl("https://appassets.androidplatform.net/assets/ui/index.html")
        if (Build.VERSION.SDK_INT >= 33) {
            onBackInvokedDispatcher.registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT) {
                handleBack()
            }
        }
    }

    private fun launcherActivities() = packageManager.queryIntentActivities(
        Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER), 0
    ).filter { it.activityInfo.packageName != packageName && it.activityInfo.exported }
        .distinctBy { ComponentName(it.activityInfo.packageName, it.activityInfo.name) }
        .sortedBy { it.loadLabel(packageManager).toString().lowercase() }

    private fun state(): String = JSONObject().apply {
        val max = audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC)
        put("volume", if (max > 0) (audio.getStreamVolume(AudioManager.STREAM_MUSIC) * 100.0 / max).roundToInt() else 0)
        put("volumeFixed", audio.isVolumeFixed)
        put("lockEnabled", policy.isAdminActive(admin))
        val battery = getSystemService(BatteryManager::class.java)
            .getIntProperty(BatteryManager.BATTERY_PROPERTY_CAPACITY)
        put("battery", if (battery in 0..100) battery else JSONObject.NULL)
    }.toString()

    private fun refreshState() {
        if (::webView.isInitialized) webView.evaluateJavascript("window.refreshAndroidState?.()", null)
    }
    private fun showHome() {
        screenState.onHomeIntent()
        // A HOME Intent can arrive before the initial page has finished loading.
        if (pageReady) webView.evaluateJavascript("showScreen('home'); setSideOpen(false)", null)
    }

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putString(SCREEN_STATE_KEY, screenState.screen)
        super.onSaveInstanceState(outState)
    }

    private val dockPreferences by lazy { getSharedPreferences("edge-dock", MODE_PRIVATE) }

    private val recentPreferences by lazy { getSharedPreferences("zard-recents", MODE_PRIVATE) }
    private val recentLaunches by lazy {
        RecentLaunches().also { history ->
            try {
                val stored = JSONArray(recentPreferences.getString("entries", "[]"))
                val items = (0 until stored.length()).mapNotNull { index ->
                    val item = stored.optJSONObject(index) ?: return@mapNotNull null
                    val component = item.optString("component")
                    if (ComponentName.unflattenFromString(component) == null) null
                    else RecentLaunches.Entry(component, item.optLong("launchedAt", -1))
                }
                history.restore(items)
            } catch (_: Exception) { /* Corrupt history is ignored, not other settings. */ }
        }
    }

    private fun saveRecents(): Boolean = try {
        val value = JSONArray().apply {
            recentLaunches.snapshot().forEach {
                put(JSONObject().put("component", it.component).put("launchedAt", it.launchedAt))
            }
        }.toString()
        recentPreferences.edit().putString("entries", value).commit()
    } catch (_: Exception) { false }

    private fun availableRecentComponents(): Set<String> = launcherActivities().map {
        ComponentName(it.activityInfo.packageName, it.activityInfo.name).flattenToString()
    }.toSet()

    private fun recentHistoryJson(): String {
        val history = recentLaunches
        val available = launcherActivities().associateBy {
            ComponentName(it.activityInfo.packageName, it.activityInfo.name).flattenToString()
        }
        val previous = history.snapshot()
        history.prune { it in available }
        if (previous != history.snapshot()) saveRecents()
        return JSONArray().apply {
            history.snapshot().forEach { entry ->
                val app = available[entry.component] ?: return@forEach
                put(JSONObject().put("component", entry.component)
                    .put("label", app.loadLabel(packageManager).toString())
                    .put("launchedAt", entry.launchedAt))
            }
        }.toString()
    }

    private fun toggleQuickTorch() {
        if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(arrayOf(Manifest.permission.CAMERA), 4201)
            Toast.makeText(this, "ライトの使用にはカメラ権限が必要です。許可後にもう一度押してください", Toast.LENGTH_LONG).show()
            return
        }
        try {
            val camera = getSystemService(CameraManager::class.java)
            val id = torchCameraId ?: camera.cameraIdList.firstOrNull { cameraId ->
                camera.getCameraCharacteristics(cameraId)
                    .get(android.hardware.camera2.CameraCharacteristics.FLASH_INFO_AVAILABLE) == true
            } ?: run {
                Toast.makeText(this, "ライト非対応の端末です", Toast.LENGTH_SHORT).show()
                return
            }
            torchCameraId = id
            camera.setTorchMode(id, !torchEnabled)
            torchEnabled = !torchEnabled
            Toast.makeText(this, if (torchEnabled) "ライト ON" else "ライト OFF", Toast.LENGTH_SHORT).show()
        } catch (_: Exception) {
            torchEnabled = false
            Toast.makeText(this, "ライトを操作できません。カメラ使用中の可能性があります", Toast.LENGTH_LONG).show()
        }
    }

    private val settingsPreferences by lazy { getSharedPreferences("zard-settings", MODE_PRIVATE) }

    // The system keyguard owns authentication. Never show a second in-app
    // lock screen after the user has already unlocked Android.
    private fun skipRedundantLockIfAuthenticated() {
        val keyguard = getSystemService(KeyguardManager::class.java)
        if (!keyguard.isDeviceLocked && pageReady && screenState.screen == "lock") {
            webView.evaluateJavascript("if (device.dataset.screen === 'lock') showScreen('home')", null)
        }
    }

    private fun requestSafeUnlock() {
        val keyguard = getSystemService(KeyguardManager::class.java)
        if (!keyguard.isDeviceLocked) {
            if (pageReady) webView.evaluateJavascript("showScreen('home')", null)
            return
        }
        if (Build.VERSION.SDK_INT >= 26) {
            keyguard.requestDismissKeyguard(this, object : KeyguardManager.KeyguardDismissCallback() {
                override fun onDismissSucceeded() {
                    if (pageReady && !keyguard.isDeviceLocked) {
                        webView.evaluateJavascript("showScreen('home')", null)
                    }
                }
                override fun onDismissError() {
                    Toast.makeText(this@MainActivity, "Androidのロック解除を完了してください", Toast.LENGTH_SHORT).show()
                }
            })
        }
    }

    inner class NativeBridge {
        @JavascriptInterface fun requestSafeUnlock() {
            runOnUiThread { this@MainActivity.requestSafeUnlock() }
        }

        @JavascriptInterface fun getUiPreference(key: String): String {
            if (key !in setOf("favorites", "flow")) return ""
            return settingsPreferences.getString(key, "") ?: ""
        }

        @JavascriptInterface fun saveUiPreference(key: String, value: String): Boolean {
            if (key !in setOf("favorites", "flow") || value.length > 2048) return false
            return try {
                if (key == "favorites") {
                    val arr = JSONArray(value)
                    val allowed = setOf("wifi", "bluetooth", "sound", "display", "flow", "lock", "info", "battery")
                    val items = (0 until arr.length()).map { arr.getString(it) }
                    if (items.size > allowed.size || items.distinct().size != items.size || items.any { it !in allowed }) return false
                } else {
                    val obj = JSONObject(value)
                    if (!obj.has("enabled") || !obj.has("level") ||
                        obj.get("enabled") !is Boolean ||
                        obj.getString("level") !in setOf("subtle", "normal", "dynamic")) return false
                }
                settingsPreferences.edit().putString(key, value).commit()
            } catch (_: Exception) { false }
        }

        @JavascriptInterface fun getQuickBrightness(): Int {
            val current = window.attributes.screenBrightness
            return if (current >= 0f) (current * 100).roundToInt().coerceIn(5, 100)
            else try { (Settings.System.getInt(contentResolver, Settings.System.SCREEN_BRIGHTNESS) * 100 / 255).coerceIn(5, 100) }
            catch (_: Settings.SettingNotFoundException) { 50 }
        }

        @JavascriptInterface fun setQuickBrightness(percent: Int) {
            runOnUiThread {
                val params = window.attributes
                params.screenBrightness = (percent.coerceIn(5, 100) / 100f)
                window.attributes = params
            }
        }

        @JavascriptInterface fun openQuickSetting(label: String) {
            runOnUiThread {
                if (label == "ライト") { toggleQuickTorch(); return@runOnUiThread }
                if (label == "画面回転") {
                    if (!Settings.System.canWrite(this@MainActivity)) {
                        AlertDialog.Builder(this@MainActivity)
                            .setTitle("画面回転の操作を許可")
                            .setMessage("自動回転をZard OSから切り替えるには、Androidの「システム設定の変更」を一度だけ許可してください。")
                            .setNegativeButton("キャンセル", null)
                            .setPositiveButton("許可画面へ") { _, _ ->
                                try {
                                    startActivity(Intent(Settings.ACTION_MANAGE_WRITE_SETTINGS)
                                        .setData(android.net.Uri.parse("package:$packageName")))
                                } catch (_: RuntimeException) {
                                    Toast.makeText(this@MainActivity, "権限設定を開けません", Toast.LENGTH_SHORT).show()
                                }
                            }.show()
                        return@runOnUiThread
                    }
                    try {
                        val enabled = Settings.System.getInt(contentResolver,
                            Settings.System.ACCELEROMETER_ROTATION, 0) == 1
                        val next = if (enabled) 0 else 1
                        val saved = Settings.System.putInt(contentResolver,
                            Settings.System.ACCELEROMETER_ROTATION, next)
                        Toast.makeText(this@MainActivity,
                            if (!saved) "自動回転を変更できません" else if (next == 1) "自動回転 ON" else "自動回転 OFF",
                            Toast.LENGTH_SHORT).show()
                    } catch (_: SecurityException) {
                        Toast.makeText(this@MainActivity, "システム設定の変更権限を確認してください", Toast.LENGTH_LONG).show()
                    }
                    return@runOnUiThread
                }

                val action = when (label) {
                    "Wi-Fi" -> if (Build.VERSION.SDK_INT >= 29) Settings.Panel.ACTION_WIFI else Settings.ACTION_WIFI_SETTINGS
                    "Bluetooth" -> Settings.ACTION_BLUETOOTH_SETTINGS
                    "低電力" -> Settings.ACTION_BATTERY_SAVER_SETTINGS
                    "バッテリー" -> Settings.ACTION_BATTERY_SAVER_SETTINGS
                    "明るさ" -> Settings.ACTION_DISPLAY_SETTINGS
                    "機内モード" -> Settings.ACTION_AIRPLANE_MODE_SETTINGS
                    else -> return@runOnUiThread
                }
                try { startActivity(Intent(action)) }
                catch (_: RuntimeException) {
                    Toast.makeText(this@MainActivity, "この端末では設定画面を開けません", Toast.LENGTH_SHORT).show()
                }
            }
        }

        @JavascriptInterface fun getNotifications(): String {
            val allowed = notificationAccess()
            if (!allowed) NotificationStore.disconnect()
            val (connected, values) = NotificationStore.snapshot()
            return JSONObject().put("access", allowed).put("connected", allowed && connected)
                .put("items", JSONArray().apply {
                    if (allowed && connected) values.forEach { item ->
                        put(JSONObject().put("key", item.key).put("packageName", item.packageName)
                            .put("appName", item.appName).put("title", item.title).put("text", item.text)
                            .put("postTime", item.postTime).put("icon", item.icon).put("clearable", item.clearable)
                            .put("deleteState", NotificationStore.deletionState(item.key)))
                    }
                }).toString()
        }
        @JavascriptInterface fun dismissNotification(key: String): String {
            if (!notificationAccess()) return "denied"
            if (NotificationStore.snapshot().second.none { it.key == key }) return "stale"
            return ZardNotificationListener.dismiss(key)
        }
        @JavascriptInterface fun openNotificationAccessSettings() {
            runOnUiThread {
                try { startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)) }
                catch (_: RuntimeException) {
                    Toast.makeText(this@MainActivity, "通知アクセス設定を開けません", Toast.LENGTH_SHORT).show()
                }
            }
        }

        @JavascriptInterface fun onScreenChanged(screen: String) {
            screenState.onScreenChanged(screen)
        }

        @JavascriptInterface fun getDock(): String = dockPreferences.getString("components", "[]") ?: "[]"

        @JavascriptInterface fun saveDock(value: String): Boolean = try {
            val input = JSONArray(value)
            val available = launcherActivities().map {
                ComponentName(it.activityInfo.packageName, it.activityInfo.name).flattenToString()
            }.toSet()
            val components = (0 until input.length()).map { input.getString(it) }
            if (components.size > available.size || components.distinct().size != components.size ||
                components.any { it !in available }) false
            else commitDockValue(dockPreferences.getString("components", null), JSONArray(components).toString()) { value ->
                val edit = dockPreferences.edit()
                if (value == null) edit.remove("components") else edit.putString("components", value)
                edit.commit()
            }
        } catch (_: Exception) { false }

        @JavascriptInterface fun getState(): String = state()

        @JavascriptInterface fun getAppVersion(): String = try {
            packageManager.getPackageInfo(packageName, 0).versionName ?: ""
        } catch (_: Exception) { "" }

        @JavascriptInterface fun getApps(): String = JSONArray().apply {
            launcherActivities().forEach {
                val icon = try {
                    val drawable = it.loadIcon(packageManager)
                    val bitmap = Bitmap.createBitmap(96, 96, Bitmap.Config.ARGB_8888)
                    drawable.setBounds(0, 0, 96, 96)
                    drawable.draw(Canvas(bitmap))
                    val bytes = ByteArrayOutputStream()
                    bitmap.compress(Bitmap.CompressFormat.PNG, 100, bytes)
                    bitmap.recycle()
                    "data:image/png;base64," + Base64.encodeToString(bytes.toByteArray(), Base64.NO_WRAP)
                } catch (_: RuntimeException) { "" }
                put(JSONObject().put("label", it.loadLabel(packageManager).toString()).put("icon", icon)
                    .put("component", ComponentName(it.activityInfo.packageName, it.activityInfo.name).flattenToString()))
            }
        }.toString()

        @JavascriptInterface fun getRecents(): String = recentHistoryJson()

        @JavascriptInterface fun removeRecent(value: String): Boolean {
            if (ComponentName.unflattenFromString(value) == null) return false
            val previous = recentLaunches.snapshot()
            if (!recentLaunches.remove(value)) return false
            if (saveRecents()) return true
            recentLaunches.restore(previous)
            return false
        }

        @JavascriptInterface fun clearRecents(): Boolean {
            val previous = recentLaunches.snapshot()
            recentLaunches.clear()
            if (saveRecents()) return true
            recentLaunches.restore(previous)
            return false
        }

        @JavascriptInterface fun launchApp(value: String) {
            // Never accept arbitrary intents or package names supplied by JavaScript.
            val component = ComponentName.unflattenFromString(value) ?: return
            if (launcherActivities().none {
                ComponentName(it.activityInfo.packageName, it.activityInfo.name) == component
            }) return
            runOnUiThread {
                try {
                    startActivity(Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
                        .setComponent(component).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED))
                    val previous = recentLaunches.snapshot()
                    if (recentLaunches.record(component.flattenToString(), System.currentTimeMillis()) &&
                        !saveRecents()) {
                        recentLaunches.restore(previous)
                        Toast.makeText(this@MainActivity, "起動履歴を保存できませんでした", Toast.LENGTH_SHORT).show()
                    }
                } catch (_: RuntimeException) {
                    Toast.makeText(this@MainActivity, "このアプリは起動できません", Toast.LENGTH_SHORT).show()
                }
            }
        }

        @JavascriptInterface fun changeMediaVolume(direction: Int): String {
            if (!audio.isVolumeFixed) {
                val max = audio.getStreamMaxVolume(AudioManager.STREAM_MUSIC)
                val step = (max / 10.0).roundToInt().coerceAtLeast(1)
                val delta = direction.coerceIn(-1, 1) * step
                val current = audio.getStreamVolume(AudioManager.STREAM_MUSIC)
                try {
                    audio.setStreamVolume(AudioManager.STREAM_MUSIC, (current + delta).coerceIn(0, max), 0)
                } catch (_: SecurityException) {
                    runOnUiThread { Toast.makeText(this@MainActivity, "メディア音量を変更できません", Toast.LENGTH_SHORT).show() }
                }
            }
            return state()
        }

        @JavascriptInterface fun lockDevice() {
            runOnUiThread {
                if (!policy.isAdminActive(admin)) {
                    Toast.makeText(this@MainActivity, "端末ロックは利用不可：設定で画面ロック権限を許可してください", Toast.LENGTH_LONG).show()
                    return@runOnUiThread
                }
                try { policy.lockNow() } catch (_: SecurityException) {
                    Toast.makeText(this@MainActivity, "端末ロック権限が無効です", Toast.LENGTH_LONG).show()
                }
            }
        }

        @JavascriptInterface fun requestLockPermission() {
            runOnUiThread {
                AlertDialog.Builder(this@MainActivity).setTitle("端末ロックを許可")
                    .setMessage("Androidの確認画面で画面ロックのみを許可します。実行後はPIN等が必要になる場合があります。アンインストール前にAndroid設定で端末管理を解除してください。許可しなくてもホームは使えます。")
                    .setNegativeButton("キャンセル", null)
                    .setPositiveButton("Androidの確認画面へ") { _, _ ->
                        try {
                            startActivity(Intent(DevicePolicyManager.ACTION_ADD_DEVICE_ADMIN)
                                .putExtra(DevicePolicyManager.EXTRA_DEVICE_ADMIN, admin)
                                .putExtra(DevicePolicyManager.EXTRA_ADD_EXPLANATION, "仮想サイドボタンから端末をロックするために使用します。"))
                        } catch (_: RuntimeException) {
                            Toast.makeText(this@MainActivity, "この端末では権限設定を開けません", Toast.LENGTH_LONG).show()
                        }
                    }.show()
            }
        }
    }

    override fun onConfigurationChanged(newConfig: Configuration) {
        super.onConfigurationChanged(newConfig)
        // Keep the document and selected screen; only update geometry after rotation.
        if (::webView.isInitialized) {
            window.decorView.requestApplyInsets()
            webView.requestLayout()
        }
    }

    override fun onResume() {
        super.onResume()
        if (!volumeObserverRegistered) {
            contentResolver.registerContentObserver(Settings.System.CONTENT_URI, true, volumeObserver)
            volumeObserverRegistered = true
        }
        if (!notificationsObserved) {
            NotificationStore.observe(notificationObserver)
            notificationsObserved = true
        }
        notificationObserver()
        lastMediaVolume = mediaVolume()
        if (::webView.isInitialized) { webView.onResume(); refreshState(); skipRedundantLockIfAuthenticated() }
    }
    override fun onPause() {
        notificationsObserved = false
        NotificationStore.unobserve(notificationObserver)
        webView.removeCallbacks(notificationUpdate)
        if (volumeObserverRegistered) {
            contentResolver.unregisterContentObserver(volumeObserver)
            volumeObserverRegistered = false
        }
        if (::webView.isInitialized) webView.onPause()
        super.onPause()
    }
    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        // Only a genuine launcher HOME request should reset the current UI screen.
        // Other intents must preserve the screen the user was using.
        if (intent.action == Intent.ACTION_MAIN && intent.hasCategory(Intent.CATEGORY_HOME)) showHome()
        refreshState()
    }
    private fun handleBack() {
        webView.evaluateJavascript("if (powerMenu.open) powerMenu.close(); else if (device.dataset.screen !== 'lock') { showScreen('home'); setSideOpen(false); }", null)
    }
    @Deprecated("Used only on Android 12L and earlier")
    override fun onBackPressed() { handleBack() }
    override fun onDestroy() { webView.removeJavascriptInterface("ZardAndroid"); webView.destroy(); super.onDestroy() }
}
