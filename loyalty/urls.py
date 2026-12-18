from django.urls import path
from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("login/", views.sign_in, name="login"),
    path("install/", views.install_app, name="install_app"),
    path("manifest.webmanifest", views.web_manifest, name="web_manifest"),
    path("service-worker.js", views.service_worker, name="service_worker"),
    path("register/", views.register, name="register"),
    path("logout/", views.sign_out, name="logout"),
    path("scan/<str:token>/", views.scan, name="scan"),
    path("staff/", views.staff_dashboard, name="staff_dashboard"),
    path("staff/qr/", views.staff_qr, name="staff_qr"),
    path("staff/qr/image/", views.qr_image, name="qr_image"),
    path("staff/install-qr/", views.staff_install_qr, name="staff_install_qr"),
    path("staff/install-qr/image/", views.install_qr_image, name="install_qr_image"),
    path("staff/redeem/", views.staff_redeem, name="staff_redeem"),
    path("staff/redeem/<str:code>/", views.staff_redeem, name="staff_confirm"),
]
