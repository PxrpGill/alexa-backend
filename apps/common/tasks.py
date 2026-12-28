from celery import shared_task

from apps.common.images import generate_image_variants
from apps.common.max import send_max_message


@shared_task(autoretry_for=(Exception,), max_retries=3, retry_backoff=True)
def generate_image_variants_task(app_label, model_name, pk, field_name):
    from django.apps import apps

    model = apps.get_model(app_label, model_name)
    try:
        instance = model.objects.get(pk=pk)
    except model.DoesNotExist:
        return

    field_file = getattr(instance, field_name)
    if field_file:
        generate_image_variants(field_file)


@shared_task(autoretry_for=(Exception,), max_retries=3, retry_backoff=True)
def send_max_notification_task(text):
    """Отправить уведомление о заявке в чат MAX."""
    send_max_message(text)


@shared_task(autoretry_for=(Exception,), max_retries=3, retry_backoff=True)
def generate_editor_image_variants_task(name):
    from types import SimpleNamespace
    from django.core.files.storage import default_storage

    generate_image_variants(SimpleNamespace(name=name, storage=default_storage))
