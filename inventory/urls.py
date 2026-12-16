from django.urls import path

from . import views

app_name = "inventory"

urlpatterns = [
    path("move/", views.move_container, name="move_container"),
    path("return/", views.return_container, name="return_container"),
    path("<int:pk>/", views.chemical_detail, name="chemical_detail"),
    path("containers/<uuid:inventory_id>/", views.container_detail, name="container_detail"),
    path("locations/<int:pk>/", views.location_detail, name="location_detail"),
]
