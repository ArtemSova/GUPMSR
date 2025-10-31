from rest_framework import serializers
from show.models import FacebookMember


class FacebookMemberSerializer(serializers.ModelSerializer):
    """
    Сериализатор для модели FacebookMember.

    Обеспечивает преобразование объектов FacebookMember в JSON формат и обратно,
    включая валидацию данных. Использует все поля модели автоматически.
    """

    class Meta:
        """
        Мета-класс для настройки сериализатора.

        Определяет модель, с которой работает сериализатор,
        и поля, которые должны быть включены в сериализацию.
        """
        model = FacebookMember
        fields = '__all__'
