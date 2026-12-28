from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from config.api import api
from apps.common.editor import upload_image
from apps.pages.icon_media import serve_tab_icon

urlpatterns = [
    path('media/pages/services/icons/<path:name>', serve_tab_icon, name='service_tab_icon'),
    path('admin/', admin.site.urls),
    path('api/v1/', api.urls),
    path('ckeditor5/image_upload/', upload_image, name='ck_editor_5_upload_file'),
    path('staff/vacancies/', include('apps.vacancies.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
