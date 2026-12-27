package com.smartautocare.smart_auto_care_new

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.app.RemoteInput
import org.json.JSONObject
import java.io.OutputStreamWriter
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

class SmartAutoCareNotificationActionReceiver : BroadcastReceiver() {
    companion object {
        private val executor = Executors.newSingleThreadExecutor()
    }

    override fun onReceive(context: Context, intent: Intent) {
        val action = intent.action ?: return
        val notificationId = intent.getIntExtra(NotificationHelper.EXTRA_NOTIFICATION_ID, 0)
        val conversationId = intent.getIntExtra(NotificationHelper.EXTRA_CONVERSATION_ID, 0)
        val notifTag = intent.getStringExtra(NotificationHelper.EXTRA_TAG)
        val androidNotifId = intent.getIntExtra(NotificationHelper.EXTRA_ANDROID_ID, notificationId)
        val senderName = intent.getStringExtra(NotificationHelper.EXTRA_TITLE) ?: "Chat"

        when (action) {
            NotificationHelper.ACTION_MARK_READ -> {
                NotificationHelper.cancelNotification(context, notifTag, androidNotifId)
                if (notificationId <= 0) return

                val pendingResult = goAsync()
                executor.execute {
                    try {
                        markNotificationRead(context, notificationId)
                    } finally {
                        pendingResult.finish()
                    }
                }
            }

            NotificationHelper.ACTION_REPLY -> {
                val replyText = RemoteInput.getResultsFromIntent(intent)
                    ?.getCharSequence(NotificationHelper.KEY_TEXT_REPLY)
                    ?.toString()
                    ?.trim()
                    ?: ""
                if (replyText.isEmpty() || conversationId <= 0) {
                    NotificationHelper.cancelNotification(context, notifTag, androidNotifId)
                    return
                }

                val pendingResult = goAsync()
                executor.execute {
                    try {
                        val sent = sendChatReply(context, conversationId, replyText)
                        if (sent && notificationId > 0) {
                            markNotificationRead(context, notificationId)
                        }
                        showReplyStatus(
                            context = context,
                            notifTag = notifTag,
                            androidNotifId = androidNotifId,
                            title = senderName,
                            body = if (sent) "You: $replyText" else "Reply failed — tap to open chat",
                            autoDismiss = sent,
                        )
                    } finally {
                        pendingResult.finish()
                    }
                }
            }
        }
    }

    private fun markNotificationRead(context: Context, notificationId: Int): Boolean {
        val token = NotificationHelper.getAuthToken(context) ?: return false
        val baseUrl = NotificationHelper.getBaseUrl(context).trimEnd('/') + "/"
        val endpoint = "${baseUrl}notifications/$notificationId/read/"

        return try {
            val conn = (URL(endpoint).openConnection() as HttpURLConnection).apply {
                requestMethod = "PATCH"
                connectTimeout = 8000
                readTimeout = 8000
                setRequestProperty("Authorization", "Token $token")
                setRequestProperty("Content-Type", "application/json")
                setRequestProperty("Accept", "application/json")
                doOutput = true
            }
            OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use { writer ->
                writer.write("{}")
                writer.flush()
            }
            val code = conn.responseCode
            conn.disconnect()
            code in 200..299
        } catch (_: Exception) {
            false
        }
    }

    private fun sendChatReply(context: Context, conversationId: Int, replyText: String): Boolean {
        val token = NotificationHelper.getAuthToken(context) ?: return false
        val baseUrl = NotificationHelper.getBaseUrl(context).trimEnd('/') + "/"
        val endpoint = "${baseUrl}chat/conversations/$conversationId/messages/"

        return try {
            val payload = JSONObject().put("content", replyText).toString()
            val conn = (URL(endpoint).openConnection() as HttpURLConnection).apply {
                requestMethod = "POST"
                connectTimeout = 10000
                readTimeout = 10000
                setRequestProperty("Authorization", "Token $token")
                setRequestProperty("Content-Type", "application/json")
                setRequestProperty("Accept", "application/json")
                doOutput = true
            }
            OutputStreamWriter(conn.outputStream, Charsets.UTF_8).use { writer ->
                writer.write(payload)
                writer.flush()
            }
            val code = conn.responseCode
            conn.disconnect()
            code in 200..299
        } catch (_: Exception) {
            false
        }
    }

    private fun showReplyStatus(
        context: Context,
        notifTag: String?,
        androidNotifId: Int,
        title: String,
        body: String,
        autoDismiss: Boolean,
    ) {
        NotificationHelper.ensureChannels(context)
        val builder = NotificationCompat.Builder(context, NotificationHelper.CHANNEL_CHAT)
            .setSmallIcon(context.applicationInfo.icon)
            .setColor(0xFF1565C0.toInt())
            .setContentTitle(title)
            .setContentText(body)
            .setSilent(true)
            .setAutoCancel(true)
        if (autoDismiss) {
            builder.setTimeoutAfter(2500L)
        }
        try {
            val manager = NotificationManagerCompat.from(context)
            if (!notifTag.isNullOrBlank()) {
                manager.notify(notifTag, androidNotifId, builder.build())
            } else {
                manager.notify(androidNotifId, builder.build())
            }
        } catch (_: SecurityException) {
            // Ignore missing permission.
        }
    }
}
