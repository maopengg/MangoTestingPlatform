from src.apps.user.models import User


def existing_guide_users(before):
    return User.objects.filter(create_time__lt=before).only('id', 'config').order_by('id').iterator(chunk_size=200)
