from django.db import models

class FacebookMember(models.Model):
    """
    Модель для хранения информации о пользователях Facebook.

    Содержит основные данные профиля, контактную информацию,
    сведения о работе, образовании и т.д.
    """

    id = models.CharField(max_length=100, primary_key=True, verbose_name="ID")
    name = models.CharField(max_length=255, verbose_name="Имя")
    join_date = models.CharField(max_length=100, blank=True, null=True)
    profile_url = models.URLField(max_length=500)

    work = models.TextField(blank=True, null=True)
    work_period = models.CharField(max_length=255, blank=True, null=True)
    education = models.TextField(blank=True, null=True)
    education_period = models.CharField(max_length=255, blank=True, null=True)
    city = models.CharField(max_length=255, blank=True, null=True)
    hometown = models.CharField(max_length=255, blank=True, null=True)
    relationship = models.CharField(max_length=255, blank=True, null=True)
    relationship_since = models.CharField(max_length=255, blank=True, null=True)
    friends_count = models.CharField(max_length=50, blank=True, null=True)
    phone = models.CharField(max_length=50, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    youtube = models.CharField(max_length=100, blank=True, null=True)

    class Meta:
        """Мета-класс для настройки модели FacebookMember."""
        db_table = 'members'
        ordering = ['name']
        verbose_name = "Пользователи"
        verbose_name_plural = "Пользователи"


class MemberList(models.Model):
    """
    Модель для хранения списков пользователей перед парсингом.

    Используется как временное хранилище для идентификаторов и имен пользователей,
    которые будут обработаны в дальнейшем.
    """

    id = models.CharField(max_length=100, primary_key=True)
    name = models.CharField(max_length=255)
    collected_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        """Мета-класс для настройки модели MemberList."""
        db_table = 'members_list'
        verbose_name = "Препарсинг"
