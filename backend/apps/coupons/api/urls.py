# -*- coding: utf-8 -*-
"""Routage API des coupons (monté sous /api/v1/coupons/)."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.CouponsVendeurView.as_view(), name="coupons"),
    path(
        "verifier/",
        views.VerifierCouponView.as_view(),
        name="verifier-coupon",
    ),
    path(
        "<int:coupon_id>/desactiver/",
        views.DesactiverCouponView.as_view(),
        name="desactiver-coupon",
    ),
]
