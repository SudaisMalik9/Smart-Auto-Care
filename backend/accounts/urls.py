from django.urls import path

from .views import (
    RegisterView,
    LoginView,
    LogoutView,
    ProfileView,
    AdminUserListView,
    WebsitePairingGenerateView,
    WebsitePairingScanView,
    WebsitePairingApproveView,
    WebsitePairingExchangeView,
    PasswordResetRequestOTPView,
    PasswordResetVerifyOTPView,
    PasswordResetConfirmView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("profile/", ProfileView.as_view(), name="profile"),
    path("admin/users/", AdminUserListView.as_view(), name="admin-user-list"),
    path(
        "password-reset/request-otp/",
        PasswordResetRequestOTPView.as_view(),
        name="password-reset-request-otp",
    ),
    path(
        "password-reset/verify-otp/",
        PasswordResetVerifyOTPView.as_view(),
        name="password-reset-verify-otp",
    ),
    path(
        "password-reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="password-reset-confirm",
    ),
    path(
        "website-pairing/generate/",
        WebsitePairingGenerateView.as_view(),
        name="website-pairing-generate",
    ),
    path(
        "website-pairing/exchange/",
        WebsitePairingExchangeView.as_view(),
        name="website-pairing-exchange",
    ),
    path(
        "website-pairing/scan/",
        WebsitePairingScanView.as_view(),
        name="website-pairing-scan",
    ),
    path(
        "website-pairing/approve/",
        WebsitePairingApproveView.as_view(),
        name="website-pairing-approve",
    ),
]
