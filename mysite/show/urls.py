from django.urls import path
from . import views

app_name = 'members'

urlpatterns = [
    path('', views.MemberListView.as_view(), name='list'),
    path('<str:id>/', views.MemberDetailView.as_view(), name='detail'),
]