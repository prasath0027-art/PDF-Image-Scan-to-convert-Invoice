from django.urls import path
from . import views

urlpatterns = [
    path('download/', views.download_invoice, name='download_invoice'),
]