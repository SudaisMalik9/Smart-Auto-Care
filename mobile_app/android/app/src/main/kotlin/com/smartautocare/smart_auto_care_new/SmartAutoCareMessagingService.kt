package com.smartautocare.smart_auto_care_new

import android.app.ActivityManager
import android.content.Context
import com.google.firebase.messaging.RemoteMessage
import io.flutter.plugins.firebase.messaging.FlutterFirebaseMessagingService

class SmartAutoCareMessagingService : FlutterFirebaseMessagingService() {
    override fun onMessageReceived(remoteMessage: RemoteMessage) {
        super.onMessageReceived(remoteMessage)

        val data = remoteMessage.data
        if (data.isEmpty()) return

        // When the app is in foreground, Flutter renders an interactive in-app banner.
        // When backgrounded or closed, render the native interactive Android notification
        // with inline Reply (for chat) and Mark as read actions.
        if (!isAppInForeground()) {
            NotificationHelper.showRichNotification(applicationContext, data)
        }
    }

    private fun isAppInForeground(): Boolean {
        val manager = getSystemService(Context.ACTIVITY_SERVICE) as? ActivityManager ?: return false
        val processes = manager.runningAppProcesses ?: return false
        val pkg = packageName
        return processes.any { process ->
            process.importance == ActivityManager.RunningAppProcessInfo.IMPORTANCE_FOREGROUND &&
                process.processName == pkg
        }
    }
}
