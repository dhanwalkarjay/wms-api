from django.urls import path
from .views import LoginView, logout_view, me

urlpatterns = [
    path('auth/login/', LoginView.as_view()),
    path('auth/logout/', logout_view),
    path('auth/me/', me),
]
