from django.urls import path

from .views import ExcelImportSourceView, ExcelImportView, ExcelTransferView

urlpatterns = [
    path("imports/<uuid:import_id>/", ExcelImportView.as_view()),
    path("imports/<uuid:import_id>/source/", ExcelImportSourceView.as_view()),
    path("<str:kind>/", ExcelTransferView.as_view()),
]
