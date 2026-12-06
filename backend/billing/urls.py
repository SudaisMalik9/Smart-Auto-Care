from django.urls import path

from .views import (
    InvoiceListCreateView,
    InvoiceDetailView,
    InvoiceBillImageView,
    InvoicePaymentListCreateView,
)

urlpatterns = [
    path(
        "invoices/",
        InvoiceListCreateView.as_view(),
        name="invoice-list-create",
    ),
    path(
        "invoices/<int:invoice_id>/",
        InvoiceDetailView.as_view(),
        name="invoice-detail",
    ),
    path(
        "invoices/<int:invoice_id>/bill-image/",
        InvoiceBillImageView.as_view(),
        name="invoice-bill-image",
    ),
    path(
        "invoices/<int:invoice_id>/payments/",
        InvoicePaymentListCreateView.as_view(),
        name="invoice-payments",
    ),
]