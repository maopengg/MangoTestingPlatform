from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from src.apps.user.selectors.onboarding import existing_guide_users
from src.apps.user.services.preferences.user_config import UserConfigService
from src.apps.user.constants import USER_GUIDE_CONFIG_ITEMS


class Command(BaseCommand):
    help = '初始化存量账号的首次引导免展示配置；默认只预览，--apply 才保存。'

    def add_arguments(self, parser):
        parser.add_argument('--before', required=True, help='固定上线时间，ISO 8601 格式，必须包含时区')
        parser.add_argument('--apply', action='store_true')

    def handle(self, *args, **options):
        try:
            before = parse_datetime(options['before'])
        except (TypeError, ValueError) as error:
            raise CommandError('--before 必须为包含时区的 ISO 8601 时间') from error
        if before is None or timezone.is_naive(before):
            raise CommandError('--before 必须为包含时区的 ISO 8601 时间')
        eligible = changed = 0
        for user in existing_guide_users(before):
            if any(item['key'] in USER_GUIDE_CONFIG_ITEMS for item in UserConfigService.read(user)):
                continue
            eligible += 1
            if options['apply'] and UserConfigService.suppress_first_login_guide(user):
                changed += 1
        self.stdout.write(f"模式：{'保存' if options['apply'] else '预览'}；待处理 {eligible}；已更新 {changed}")
