from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import FacebookMemberViewSet

# Роутер для автоматической генерации URL patterns
router = DefaultRouter()
router.register(r'facebook-members', FacebookMemberViewSet, basename='facebookmember')

"""
URL configuration for FacebookMember API endpoints.

Использует DefaultRouter для автоматического создания стандартных
CRUD endpoints для модели FacebookMember через ViewSet.
"""
urlpatterns = [
    path('', include(router.urls)),
]
