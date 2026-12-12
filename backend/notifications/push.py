import json
import logging
from dataclasses import dataclass
from pathlib import Path

import requests
from django.conf import settings
from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2 import service_account

from .models import DeviceToken, Notification, PushDeliveryLog

logger = logging.getLogger(__name__)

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


def build_fcm_message_payload(notification, device_token):
    """Build a Firebase Cloud Messaging HTTP v1 message payload."""
    message = {
        "token": device_token.token,
        "notification": {
            "title": notification.title,
            "body": notification.message,
        },
        "data": {
            "notification_id": str(notification.id),
            "notification_type": str(notification.notification_type),
            "related_url": str(notification.related_url or ""),
        },
    }

    if device_token.platform == DeviceToken.Platform.ANDROID:
        message["android"] = {
            "priority": "HIGH",
            "notification": {
                "channel_id": "smart_auto_care_default",
                "sound": "default",
            },
        }
    elif device_token.platform == DeviceToken.Platform.IOS:
        message["apns"] = {
            "payload": {
                "aps": {
                    "sound": "default",
                }
            }
        }
    elif device_token.platform == DeviceToken.Platform.WEB:
        message["webpush"] = {
            "notification": {
                "title": notification.title,
                "body": notification.message,
            }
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

    def _load_credentials(self):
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
            logger.warning(
                "FCM push failed for notification=%s device=%s: %s",
                notification.id,
                device_token.id,
                error_msg,
            )
            return PushResult(
                success=False,
                provider=self.provider_name,
                status=PushDeliveryLog.Status.FAILED,
                error=error_msg,
                deactivate_token=deactivate,
            )

        except Exception as exc:
            logger.warning(
                "FCM push exception for notification=%s device=%s: %s",
                notification.id,
                device_token.id,
                exc,
            )
            return PushResult(
                success=False,
                provider=self.provider_name,
                status=PushDeliveryLog.Status.FAILED,
                error=str(exc),
            )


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
            return FCMv1PushProvider(
                project_id=project_id,
                service_account_file=service_account_file if has_file else "",
                service_account_json=service_account_json if has_json else "",
                timeout_seconds=timeout_seconds,
            )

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
