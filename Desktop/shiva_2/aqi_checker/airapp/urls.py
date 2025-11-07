from django.urls import path
from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('api/air-quality/', views.air_quality_api, name='air_quality_api'),
    path('api/add-comment/', views.add_comment, name='add_comment'),
    path('api/comments/', views.get_comments, name='get_comments'),
    path('precautions/', views.precautions_view, name='precautions'),
    path('trends/', views.trends_view, name='trends'),
]
