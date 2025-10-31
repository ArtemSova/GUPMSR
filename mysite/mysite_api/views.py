from rest_framework import viewsets, permissions, filters
from .serializers import FacebookMemberSerializer
from show.models import FacebookMember


class ReadOnly(permissions.BasePermission):
    """
    Разрешает только безопасные методы (GET, HEAD, OPTIONS).
    Полностью запрещает запись для всех пользователей.
    """
    def has_permission(self, request, view):
        return request.method in permissions.SAFE_METHODS


class FacebookMemberViewSet(viewsets.ModelViewSet):
    """
    ViewSet для модели FacebookMember.

    Предоставляет стандартные CRUD операции (Create, Retrieve, Update, Delete)
    для объектов FacebookMember через REST API.
    Поддерживает поиск и сортировку данных.
    """

    queryset = FacebookMember.objects.all()
    serializer_class = FacebookMemberSerializer
    permission_classes = [ReadOnly]
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ['name', 'city', 'hometown', 'email', 'phone']
    ordering_fields = ['name']
