package com.smartautocare.smart_auto_care_new

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.app.Person
import androidx.core.app.RemoteInput

object NotificationHelper {
    const val CHANNEL_CHAT = "smart_auto_care_chat"
    const val CHANNEL_ALERTS = "smart_auto_care_alerts"
    const val CHANNEL_DEFAULT = "smart_auto_care_default"

    const val ACTION_REPLY = "com.smartautocare.smart_auto_care.ACTION_REPLY"
    const val ACTION_MARK_READ = "com.smartautocare.smart_auto_care.ACTION_MARK_READ"
    const val KEY_TEXT_REPLY = "key_text_reply"

    const val EXTRA_NOTIFICATION_ID = "notification_id"
    const val EXTRA_CONVERSATION_ID = "conversation_id"
    const val EXTRA_CATEGORY = "category"
    const val EXTRA_RELATED_URL = "related_url"
    const val EXTRA_TITLE = "title"
    const val EXTRA_BODY = "body"
    const val EXTRA_TAG = "notif_tag"
    const val EXTRA_ANDROID_ID = "android_notif_id"

    private const val PREFS_NAME = "smart_auto_care_notif_prefs"
    private const val KEY_BASE_URL = "api_base_url"
    private const val KEY_AUTH_TOKEN = "auth_token"

    fun ensureChannels(context: Context) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
        val manager = context.getSystemService(NotificationManager::class.java) ?: return

        val channels = listOf(
            NotificationChannel(
                CHANNEL_CHAT,
                "Chat Messages",
                NotificationManager.IMPORTANCE_HIGH,
            ).apply {
                description = "Direct messages from workshops and customers with quick reply"
                enableVibration(true)
            },
            NotificationChannel(
                CHANNEL_ALERTS,
                "Service & Billing Alerts",
                NotificationManager.IMPORTANCE_HIGH,
            ).apply {
                description = "Repairs, inspection approvals, invoices, payments, and maintenance reminders"
                enableVibration(true)
            },
            NotificationChannel(
                CHANNEL_DEFAULT,
                "Smart Auto Care Updates",
                NotificationManager.IMPORTANCE_HIGH,
            ).apply {
                description = "Appointments, branch approvals, and general account updates"
                enableVibration(true)
            },
        )
        channels.forEach { manager.createNotificationChannel(it) }
    }

    fun saveSession(context: Context, baseUrl: String?, authToken: String?) {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val editor = prefs.edit()
        if (!baseUrl.isNullOrBlank()) {
            editor.putString(KEY_BASE_URL, baseUrl.trim())
        }
        if (authToken != null) {
            if (authToken.isBlank()) {
                editor.remove(KEY_AUTH_TOKEN)
            } else {
                editor.putString(KEY_AUTH_TOKEN, authToken.trim())
            }
        }
        editor.apply()
    }

    fun clearAuthToken(context: Context) {
        context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            .edit()
            .remove(KEY_AUTH_TOKEN)
            .apply()
    }

    fun getBaseUrl(context: Context): String {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        return prefs.getString(KEY_BASE_URL, "http://127.0.0.1:8000/api/")
            ?.takeIf { it.isNotBlank() }
            ?: "http://127.0.0.1:8000/api/"
    }

    fun getAuthToken(context: Context): String? {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        return prefs.getString(KEY_AUTH_TOKEN, null)?.takeIf { it.isNotBlank() }
    }

    fun showRichNotification(context: Context, data: Map<String, String>) {
        ensureChannels(context)

        val notificationIdStr = data["notification_id"] ?: ""
        val notificationId = notificationIdStr.toIntOrNull() ?: 0
        val category = (data["category"] ?: data["notification_type"] ?: "SYSTEM").uppercase()
        val channelId = when (data["channel_id"]) {
            CHANNEL_CHAT -> CHANNEL_CHAT
            CHANNEL_ALERTS -> CHANNEL_ALERTS
            else -> CHANNEL_DEFAULT
        }
        val title = (data["title"] ?: "Smart Auto Care").trim().ifEmpty { "Smart Auto Care" }
        val body = (data["body"] ?: "").trim()
        if (body.isEmpty()) return

        val senderName = (data["sender_name"] ?: title).trim().ifEmpty { title }
        val relatedUrl = (data["related_url"] ?: "").trim()
        val conversationId = (data["conversation_id"] ?: "").toIntOrNull() ?: 0
        val canReply = data["can_reply"] == "true" && conversationId > 0
        val canMarkRead = data["can_mark_read"] != "false" && notificationId > 0
        val notifTag = (data["tag"] ?: "notif_$notificationId").ifBlank { "notif_$notificationId" }
        val androidNotifId = if (canReply) {
            100000 + conversationId
        } else if (notificationId > 0) {
            notificationId
        } else {
            (System.currentTimeMillis() % Int.MAX_VALUE).toInt()
        }

        // Content tap intent -> launches MainActivity with notification payload
        val openIntent = Intent(context, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP
            putExtra(EXTRA_NOTIFICATION_ID, notificationId)
            putExtra(EXTRA_CONVERSATION_ID, conversationId)
            putExtra(EXTRA_CATEGORY, category)
            putExtra(EXTRA_RELATED_URL, relatedUrl)
            putExtra(EXTRA_TITLE, title)
            putExtra(EXTRA_BODY, body)
        }
        val openPendingIntent = PendingIntent.getActivity(
            context,
            androidNotifId * 10 + 1,
            openIntent,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )

        val builder = NotificationCompat.Builder(context, channelId)
            .setSmallIcon(context.applicationInfo.icon)
            .setColor(0xFF1565C0.toInt())
            .setContentTitle(title)
            .setContentText(body)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setDefaults(NotificationCompat.DEFAULT_ALL)
            .setAutoCancel(true)
            .setVisibility(NotificationCompat.VISIBILITY_PUBLIC)
            .setContentIntent(openPendingIntent)

        if (canReply) {
            val me = Person.Builder().setName("You").build()
            val sender = Person.Builder().setName(senderName).build()
            val messagingStyle = NotificationCompat.MessagingStyle(me)
                .addMessage(body, System.currentTimeMillis(), sender)
            builder
                .setCategory(NotificationCompat.CATEGORY_MESSAGE)
                .setStyle(messagingStyle)

            val remoteInput = RemoteInput.Builder(KEY_TEXT_REPLY)
                .setLabel("Reply to $senderName...")
                .build()

            val replyIntent = Intent(context, SmartAutoCareNotificationActionReceiver::class.java).apply {
                action = ACTION_REPLY
                putExtra(EXTRA_NOTIFICATION_ID, notificationId)
                putExtra(EXTRA_CONVERSATION_ID, conversationId)
                putExtra(EXTRA_TITLE, senderName)
                putExtra(EXTRA_TAG, notifTag)
                putExtra(EXTRA_ANDROID_ID, androidNotifId)
            }
            val replyFlags = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_MUTABLE
            } else {
                PendingIntent.FLAG_UPDATE_CURRENT
            }
            val replyPendingIntent = PendingIntent.getBroadcast(
                context,
                androidNotifId * 10 + 2,
                replyIntent,
                replyFlags,
            )
            val replyAction = NotificationCompat.Action.Builder(
                android.R.drawable.ic_menu_send,
                "Reply",
                replyPendingIntent,
            )
                .addRemoteInput(remoteInput)
                .setAllowGeneratedReplies(true)
                .build()
            builder.addAction(replyAction)
        } else {
            builder
                .setCategory(NotificationCompat.CATEGORY_STATUS)
                .setStyle(NotificationCompat.BigTextStyle().bigText(body))
        }

        if (canMarkRead) {
            val markReadIntent = Intent(context, SmartAutoCareNotificationActionReceiver::class.java).apply {
                action = ACTION_MARK_READ
                putExtra(EXTRA_NOTIFICATION_ID, notificationId)
                putExtra(EXTRA_TAG, notifTag)
                putExtra(EXTRA_ANDROID_ID, androidNotifId)
            }
            val markReadPendingIntent = PendingIntent.getBroadcast(
                context,
                androidNotifId * 10 + 3,
                markReadIntent,
                PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
            )
            builder.addAction(
                android.R.drawable.checkbox_on_background,
                "Mark as read",
                markReadPendingIntent,
            )
        }

        try {
            NotificationManagerCompat.from(context).notify(notifTag, androidNotifId, builder.build())
        } catch (_: SecurityException) {
            // POST_NOTIFICATIONS permission not yet granted on Android 13+.
        }
    }

    fun cancelNotification(context: Context, tag: String?, androidNotifId: Int) {
        try {
            val manager = NotificationManagerCompat.from(context)
            if (!tag.isNullOrBlank()) {
                manager.cancel(tag, androidNotifId)
            } else {
                manager.cancel(androidNotifId)
            }
        } catch (_: Exception) {
            // Ignore cancellation errors.
        }
    }
}
