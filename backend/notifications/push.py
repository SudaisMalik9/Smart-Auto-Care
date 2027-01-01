import json
import logging
import re
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import requests
from django.conf import settings
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2 import service_account

from .models import DeviceToken, Notification, PushDeliveryLog

logger = logging.getLogger(__name__)

_FCM_PROVIDER_LOCK = threading.Lock()
_CACHED_FCM_KEY = None
_CACHED_FCM_PROVIDER = None

FCM_MESSAGING_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
FCM_V1_ENDPOINT_TEMPLATE = (
    "https://fcm.googleapis.com/v1/projects/{project_id}/messages:send"
)
INVALID_FCM_ERROR_CODES = {
    "UNREGISTERED",
    "SENDER_ID_MISMATCH",
}


@dataclass(frozen=True)
class PushResult:
    success: bool
    provider: str
    status: str
    message_id: str = ""
    error: str = ""
    deactivate_token: bool = False


CHAT_URL_PATTERN = re.compile(r"^/chat/conversations/(\d+)/messages/?$")
BOILERPLATE_SUFFIXES = (
    " Please review and respond to the proposed work.",
    " Please review and respond.",
    " Please book a workshop appointment.",
    " You can now sign in to open your Branch Manager Dashboard.",
    " Sign in to open your Branch Manager Dashboard.",
    " Open your invitation email to accept.",
)


def _condense_push_text(text, max_length=140):
    """Keep only high-signal notification text without verbose boilerplate."""
    cleaned = " ".join(str(text or "").split()).strip()
    for suffix in BOILERPLATE_SUFFIXES:
        if cleaned.endswith(suffix.strip()):
            cleaned = cleaned[: -len(suffix.strip())].strip()
    if len(cleaned) > max_length:
        cleaned = f"{cleaned[: max_length - 3].rstrip()}..."
    return cleaned


def build_push_metadata(notification):
    """
    Derive concise, high-signal structured metadata for every notification:
      - Chat notifications show sender/workshop as title, actual message as body,
        channel 'smart_auto_care_chat', conversation_id, and can_reply='true'.
      - Alerts (repairs, approvals, invoices, payments, maintenance, assistance)
        use channel 'smart_auto_care_alerts' with condensed high-signal body.
      - General/appointments use channel 'smart_auto_care_default'.
      - Every notification supports 'Mark as read' (can_mark_read='true').
    """
    related_url = str(notification.related_url or "").strip()
    notif_type = str(notification.notification_type or "SYSTEM").upper()
    raw_title = " ".join(str(notification.title or "").split()).strip()
    raw_message = " ".join(str(notification.message or "").split()).strip()

    chat_match = CHAT_URL_PATTERN.match(related_url)
    is_chat = chat_match is not None and raw_title.lower() != "new customer conversation"
    conversation_id = chat_match.group(1) if chat_match else ""

    sender_name = ""
    push_title = raw_title[:80]
    push_body = _condense_push_text(raw_message, max_length=140)

    if is_chat:
        category = "CHAT"
        channel_id = "smart_auto_care_chat"
        if ": " in raw_message:
            maybe_sender, maybe_body = raw_message.split(": ", 1)
            if 0 < len(maybe_sender.strip()) <= 60 and maybe_body.strip():
                sender_name = maybe_sender.strip()
                push_title = sender_name
                push_body = _condense_push_text(maybe_body.strip(), max_length=140)
        if not sender_name:
            sender_name = push_title or "Smart Auto Care"
        group_key = f"smart_auto_care_chat_{conversation_id}"
        tag = f"chat_{conversation_id}"
        can_reply = "true"
    else:
        if chat_match is not None:
            category = "CHAT"
            channel_id = "smart_auto_care_chat"
        elif notif_type in (
            Notification.NotificationType.REPAIR_UPDATE,
            Notification.NotificationType.CUSTOMER_APPROVAL,
            Notification.NotificationType.INVOICE,
            Notification.NotificationType.PAYMENT,
            Notification.NotificationType.MAINTENANCE_REMINDER,
            Notification.NotificationType.MECHANIC_ASSIGNMENT,
        ) or related_url.startswith("/assistance/"):
            category = (
                "ASSISTANCE"
                if related_url.startswith("/assistance/")
                else notif_type
            )
            channel_id = "smart_auto_care_alerts"
        else:
            category = notif_type
            channel_id = "smart_auto_care_default"

        group_key = f"smart_auto_care_{category.lower()}"
        tag = f"notif_{notification.id}"
        can_reply = "false"

    return {
        "notification_id": str(notification.id),
        "notification_type": notif_type,
        "category": category,
        "channel_id": channel_id,
        "title": push_title,
        "body": push_body,
        "sender_name": sender_name,
        "related_url": related_url,
        "conversation_id": conversation_id,
        "group_key": group_key,
        "tag": tag,
        "can_reply": can_reply,
        "can_mark_read": "true",
    }


def build_fcm_message_payload(notification, device_token):
    """
    Build a Firebase Cloud Messaging HTTP v1 message payload.

    Android devices receive a high-priority data-only message so our native
    SmartAutoCareMessagingService always renders rich interactive Android
    notifications (inline Reply for chat + Mark as read for all notifications)
    whether the app is foreground, background, or closed.
    """
    data = build_push_metadata(notification)
    message = {
        "token": device_token.token,
        "data": data,
    }

    if device_token.platform == DeviceToken.Platform.ANDROID:
        message["android"] = {
            "priority": "HIGH",
        }
    elif device_token.platform == DeviceToken.Platform.IOS:
        message["notification"] = {
            "title": data["title"],
            "body": data["body"],
        }
        message["apns"] = {
            "payload": {
                "aps": {
                    "sound": "default",
                }
            }
        }
    elif device_token.platform == DeviceToken.Platform.WEB:
        message["notification"] = {
            "title": data["title"],
            "body": data["body"],
        }
        message["webpush"] = {
            "notification": {
                "title": data["title"],
                "body": data["body"],
            }
        }
    else:
        message["notification"] = {
            "title": data["title"],
            "body": data["body"],
        }

    return {"message": message}


class ConsolePushProvider:
    """Safe local/CI push provider that logs payloads without external calls."""

    provider_name = "console"

    def __init__(self, fallback_reason=""):
        self.fallback_reason = fallback_reason

    def send(self, notification, device_token):
        payload = build_fcm_message_payload(notification, device_token)
        logger.info(
            "Push notification [console%s] to user=%s platform=%s payload=%s",
            f":{self.fallback_reason}" if self.fallback_reason else "",
            notification.recipient_id,
            device_token.platform,
            json.dumps(payload),
        )
        return PushResult(
            success=True,
            provider=self.provider_name,
            status=PushDeliveryLog.Status.SENT,
            message_id=f"console-{notification.id}-{device_token.id}",
        )


class DisabledPushProvider:
    """No-op provider used when push delivery is explicitly disabled."""

    provider_name = "disabled"

    def send(self, notification, device_token):
        return PushResult(
            success=False,
            provider=self.provider_name,
            status=PushDeliveryLog.Status.SKIPPED,
            error="Push notifications are disabled.",
        )


class FCMv1PushProvider:
    """Firebase Cloud Messaging HTTP v1 push provider (delivery only)."""

    provider_name = "fcm_v1"

    def __init__(
        self,
        *,
        project_id,
        service_account_file="",
        service_account_json="",
        timeout_seconds=5,
    ):
        self.project_id = project_id.strip()
        self.service_account_file = (service_account_file or "").strip()
        self.service_account_json = (service_account_json or "").strip()
        self.timeout_seconds = timeout_seconds
        self._credentials = None
        self._cred_lock = threading.Lock()

    def _load_credentials(self):
        with self._cred_lock:
            if self._credentials is None:
                if self.service_account_json:
                    info = json.loads(self.service_account_json)
                    if not self.project_id:
                        self.project_id = str(info.get("project_id", "")).strip()
                    self._credentials = (
                        service_account.Credentials.from_service_account_info(
                            info,
                            scopes=[FCM_MESSAGING_SCOPE],
                        )
                    )
                elif self.service_account_file:
                    cred_path = Path(self.service_account_file)
                    if not self.project_id and cred_path.is_file():
                        with cred_path.open("r", encoding="utf-8") as fh:
                            info = json.load(fh)
                        self.project_id = str(info.get("project_id", "")).strip()
                    self._credentials = (
                        service_account.Credentials.from_service_account_file(
                            str(cred_path),
                            scopes=[FCM_MESSAGING_SCOPE],
                        )
                    )
                else:
                    raise ValueError("FCM service account credentials are missing.")

            if not self._credentials.valid or not self._credentials.token:
                self._credentials.refresh(GoogleAuthRequest())

            return self._credentials.token

    @staticmethod
    def _extract_fcm_error(response):
        error_message = f"FCM HTTP {response.status_code}"
        deactivate_token = response.status_code == 404

        try:
            body = response.json()
        except ValueError:
            return error_message, deactivate_token

        err = body.get("error") if isinstance(body, dict) else None
        if not isinstance(err, dict):
            return error_message, deactivate_token

        msg = err.get("message") or error_message
        details = err.get("details") or []
        fcm_code = ""
        for detail in details:
            if isinstance(detail, dict) and detail.get("errorCode"):
                fcm_code = str(detail["errorCode"]).upper()
                break

        if fcm_code in INVALID_FCM_ERROR_CODES:
            deactivate_token = True
        elif (
            err.get("status") == "INVALID_ARGUMENT"
            and "registration token" in str(msg).lower()
        ):
            deactivate_token = True

        if fcm_code:
            msg = f"{fcm_code}: {msg}"

        return msg, deactivate_token

    def send(self, notification, device_token):
        max_retries = max(
            0, int(getattr(settings, "NOTIFICATION_MAX_RETRIES", 2) or 0)
        )
        last_result = None

        for attempt in range(max_retries + 1):
            try:
                access_token = self._load_credentials()
                if not self.project_id:
                    raise ValueError("FCM_PROJECT_ID is not configured.")

                url = FCM_V1_ENDPOINT_TEMPLATE.format(project_id=self.project_id)
                payload = build_fcm_message_payload(notification, device_token)

                response = requests.post(
                    url,
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        "Content-Type": "application/json; charset=UTF-8",
                    },
                    json=payload,
                    timeout=self.timeout_seconds,
                )

                if 200 <= response.status_code < 300:
                    body = response.json() if response.content else {}
                    message_id = (
                        str(body.get("name", ""))
                        if isinstance(body, dict)
                        else ""
                    )
                    return PushResult(
                        success=True,
                        provider=self.provider_name,
                        status=PushDeliveryLog.Status.SENT,
                        message_id=message_id,
                    )

                error_msg, deactivate = self._extract_fcm_error(response)
                last_result = PushResult(
                    success=False,
                    provider=self.provider_name,
                    status=PushDeliveryLog.Status.FAILED,
                    error=error_msg,
                    deactivate_token=deactivate,
                )
                # Only retry transient 5xx / 429 FCM errors, never invalid tokens or 4xx.
                if (
                    response.status_code not in (429, 500, 502, 503, 504)
                    or deactivate
                    or attempt >= max_retries
                ):
                    logger.warning(
                        "FCM push failed for notification=%s device=%s: %s",
                        notification.id,
                        device_token.id,
                        error_msg,
                    )
                    return last_result

            except Exception as exc:
                last_result = PushResult(
                    success=False,
                    provider=self.provider_name,
                    status=PushDeliveryLog.Status.FAILED,
                    error=str(exc),
                )
                if attempt >= max_retries:
                    logger.warning(
                        "FCM push exception for notification=%s device=%s: %s",
                        notification.id,
                        device_token.id,
                        exc,
                    )
                    return last_result

            backoff = float(
                getattr(settings, "NOTIFICATION_RETRY_BACKOFF_SECONDS", 0.5) or 0.0
            )
            if backoff > 0 and "test" not in __import__("sys").argv:
                time.sleep(backoff * (2 ** attempt))

        return last_result


def get_push_provider():
    backend = str(
        getattr(settings, "PUSH_NOTIFICATION_BACKEND", "console") or "console"
    ).strip().lower()

    if backend == "disabled":
        return DisabledPushProvider()

    if backend == "fcm":
        project_id = str(getattr(settings, "FCM_PROJECT_ID", "") or "").strip()
        service_account_file = str(
            getattr(settings, "FCM_SERVICE_ACCOUNT_FILE", "") or ""
        ).strip()
        service_account_json = str(
            getattr(settings, "FCM_SERVICE_ACCOUNT_JSON", "") or ""
        ).strip()
        timeout_seconds = int(
            getattr(settings, "FCM_REQUEST_TIMEOUT_SECONDS", 5) or 5
        )

        has_file = bool(
            service_account_file and Path(service_account_file).is_file()
        )
        has_json = bool(service_account_json)

        if has_file or has_json:
            global _CACHED_FCM_KEY, _CACHED_FCM_PROVIDER
            cache_key = (
                project_id,
                service_account_file if has_file else "",
                service_account_json if has_json else "",
                timeout_seconds,
            )
            with _FCM_PROVIDER_LOCK:
                if _CACHED_FCM_PROVIDER is None or _CACHED_FCM_KEY != cache_key:
                    _CACHED_FCM_PROVIDER = FCMv1PushProvider(
                        project_id=project_id,
                        service_account_file=service_account_file if has_file else "",
                        service_account_json=service_account_json if has_json else "",
                        timeout_seconds=timeout_seconds,
                    )
                    _CACHED_FCM_KEY = cache_key
                return _CACHED_FCM_PROVIDER

        logger.warning(
            "PUSH_NOTIFICATION_BACKEND is set to 'fcm' but no valid FCM "
            "service account credentials are configured. Falling back to "
            "console push provider."
        )
        return ConsolePushProvider(fallback_reason="fcm_unconfigured")

    return ConsolePushProvider()


def dispatch_push_for_notification(notification_id, provider=None):
    """
    Deliver push notifications to all active devices of a notification's
    recipient and record delivery logs. Never raises transport errors.
    """
    notification = (
        Notification.objects.select_related("recipient")
        .filter(pk=notification_id)
        .first()
    )
    if notification is None:
        return []

    active_tokens = list(
        DeviceToken.objects.filter(
            user_id=notification.recipient_id,
            is_active=True,
        ).order_by("id")
    )
    if not active_tokens:
        return []

    push_provider = provider or get_push_provider()
    delivery_logs = []

    for device_token in active_tokens:
        try:
            result = push_provider.send(notification, device_token)
        except Exception as exc:
            logger.exception(
                "Unexpected push provider failure for notification=%s device=%s",
                notification.id,
                device_token.id,
            )
            result = PushResult(
                success=False,
                provider=getattr(push_provider, "provider_name", "unknown"),
                status=PushDeliveryLog.Status.FAILED,
                error=str(exc),
            )

        log = PushDeliveryLog.objects.create(
            notification=notification,
            device_token=device_token,
            provider=result.provider,
            status=result.status,
            provider_message_id=result.message_id[:255],
            error_message=result.error,
        )
        delivery_logs.append(log)

        if result.deactivate_token and device_token.is_active:
            device_token.is_active = False
            device_token.save(update_fields=["is_active", "updated_at"])

    return delivery_logs
