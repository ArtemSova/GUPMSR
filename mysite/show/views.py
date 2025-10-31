import re

from django.views.generic import ListView, DetailView
from django.db.models import Q

from .models import FacebookMember


class MemberListView(ListView):
    """
    Представление для отображения списка пользователей Facebook для home страницы.

    Поддерживает поиск по имени, месту работы, образованию, городу и родному городу
    с использованием регулярных выражений. Содержит пагинацию.
    """

    model = FacebookMember
    template_name = 'show/list.html'
    context_object_name = 'members'
    paginate_by = 20

    def get_queryset(self):
        """
        Возвращает queryset с фильтрацией по поисковому запросу.

        Поиск осуществляется по полям:
        - name (имя)
        - work (место работы)
        - education (образование)
        - city (город)
        - hometown (родной город)

        Использует регулярные выражения с регистронезависимым поиском для кириллицы.
        """

        queryset = super().get_queryset()
        query = self.request.GET.get('q')
        if query:
            queryset = queryset.filter(
                Q(name__regex=r'(?i)' + re.escape(query)) |
                Q(work__regex=r'(?i)' + re.escape(query)) |
                Q(education__regex=r'(?i)' + re.escape(query)) |
                Q(city__regex=r'(?i)' + re.escape(query)) |
                Q(hometown__regex=r'(?i)' + re.escape(query))
            ).distinct()
        return queryset

    def get_context_data(self, **kwargs):
        """
        Добавляет поисковый запрос в контекст шаблона.

        Позволяет отображать введенный запрос в поле поиска после
        выполнения поиска.
        """

        context = super().get_context_data(**kwargs)
        context['search_query'] = self.request.GET.get('q', '')
        return context


class MemberDetailView(DetailView):
    """
    Представление для отображения детальной информации о пользователе Facebook.

    Отображает полную информацию о конкретном пользователе
    на основе его идентификатора.
    """

    model = FacebookMember
    template_name = 'show/detail.html'
    context_object_name = 'member'
    pk_url_kwarg = 'id'
