package com.smartautocare.smart_auto_care_new

import android.content.Intent
import android.os.Bundle
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    companion object {
        private const val CHANNEL = "smart_auto_care/notifications"
    }

    private var methodChannel: MethodChannel? = null
    private var pendingTapPayload: Map<String, Any>? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        NotificationHelper.ensureChannels(this)
        captureNotificationIntent(intent)
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)
        val payload = extractNotificationPayload(intent)
        if (payload != null) {
            pendingTapPayload = payload
            methodChannel?.invokeMethod("onNotificationTap", payload)
        }
    }

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        methodChannel = MethodChannel(flutterEngine.dartExecutor.binaryMessenger, CHANNEL).apply {
            setMethodCallHandler { call, result ->
                when (call.method) {
                    "syncSession" -> {
                        val baseUrl = call.argument<String>("baseUrl")
                        val authToken = call.argument<String>("authToken")
                        NotificationHelper.saveSession(this@MainActivity, baseUrl, authToken)
                        result.success(true)
                    }
                    "clearSession" -> {
                        NotificationHelper.clearAuthToken(this@MainActivity)
                        result.success(true)
                    }
                    "getInitialNotificationAction" -> {
                        val payload = pendingTapPayload
                        pendingTapPayload = null
                        result.success(payload)
                    }
                    else -> result.notImplemented()
                }
            }
        }
    }

    private fun captureNotificationIntent(intent: Intent?) {
        val payload = extractNotificationPayload(intent)
        if (payload != null) {
            pendingTapPayload = payload
        }
    }

    private fun extractNotificationPayload(intent: Intent?): Map<String, Any>? {
        if (intent == null) return null
        val notificationId = intent.getIntExtra(NotificationHelper.EXTRA_NOTIFICATION_ID, 0)
        val conversationId = intent.getIntExtra(NotificationHelper.EXTRA_CONVERSATION_ID, 0)
        val category = intent.getStringExtra(NotificationHelper.EXTRA_CATEGORY) ?: ""
        val relatedUrl = intent.getStringExtra(NotificationHelper.EXTRA_RELATED_URL) ?: ""
        val title = intent.getStringExtra(NotificationHelper.EXTRA_TITLE) ?: ""
        val body = intent.getStringExtra(NotificationHelper.EXTRA_BODY) ?: ""
        if (notificationId == 0 && conversationId == 0 && relatedUrl.isEmpty()) {
            return null
        }
        return mapOf(
            "notification_id" to notificationId,
            "conversation_id" to conversationId,
            "category" to category,
            "related_url" to relatedUrl,
            "title" to title,
            "body" to body,
        )
    }
}
