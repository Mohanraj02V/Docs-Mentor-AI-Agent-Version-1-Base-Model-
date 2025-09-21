from django.urls import path
from . import views

urlpatterns = [
    path('', views.IndexView.as_view(), name='index'),
    path('process/', views.ProcessDocumentationView.as_view(), name='process_documentation'),
    path('result/<uuid:request_id>/', views.ResultView.as_view(), name='result'),
    path('download/<uuid:request_id>/', views.DownloadResultView.as_view(), name='download_result'),
    path('history/', views.HistoryView.as_view(), name='history'),
    path('batch/', views.BatchProcessView.as_view(), name='batch_process'),
]