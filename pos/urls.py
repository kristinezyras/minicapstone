from django.urls import path
from . import views

urlpatterns = [
    path("", views.welcome, name="welcome"),
    path("staff/", views.staff_login, name="staff_login"),
    path("admin-pin/", views.admin_pin, name="admin_pin"),
    path("forgot/", views.forgot, name="forgot"),
    path("logout/", views.logout, name="logout"),
    path("order/", views.order, name="order"),
    path("queue/", views.queue, name="queue"),
    path("queue/<int:order_id>/<str:action>/", views.queue_action, name="queue_action"),
    path("menu/add/", views.add_item, name="add_item"),
    path("menu/category/add/", views.category_add, name="category_add"),
    path("menu/category/<int:category_id>/rename/", views.category_rename, name="category_rename"),
    path("reset-sales/", views.reset_sales, name="reset_sales"),
    path("photos/", views.photos, name="photos"),
    path("dashboard/", views.dashboard, name="dashboard"),
]
