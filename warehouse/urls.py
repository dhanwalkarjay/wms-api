from django.urls import path
from . import views

urlpatterns = [
    path('warehouse/map/', views.map_view),
    path('pallets/', views.pallet_list),
    path('pallets/<int:pallet_id>/', views.pallet_detail),
    path('pallets/load/', views.load_view),
    path('locations/<str:location_code>/unload/', views.unload_view),
    path('shuttle/', views.shuttle_view),
    path('dashboard/summary/', views.dashboard_summary),
    path('dashboard/history/', views.dashboard_history),
    path('dashboard/events/', views.dashboard_events),
    path('users/', views.user_list_create),
    path('users/<int:user_id>/', views.user_update_delete),
    path('users/<int:user_id>/set-password/', views.set_password),
]
