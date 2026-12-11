from django.db import migrations


def unify_version_statuses(apps, schema_editor):
    alias = schema_editor.connection.alias
    info_releases = apps.get_model('auto_api', 'ApiInfoRelease').objects.using(alias)
    case_releases = apps.get_model('auto_api', 'ApiCaseRelease').objects.using(alias)
    info_releases.filter(status='archived', version_no__isnull=True).update(status='frozen')
    info_releases.filter(status='archived', version_no__isnull=False).update(status='deprecated')
    case_releases.filter(status='archived', version_no__isnull=True).update(status='frozen')
    case_releases.filter(status='archived', version_no__isnull=False).update(status='deprecated')


def restore_archived_statuses(apps, schema_editor):
    alias = schema_editor.connection.alias
    info_releases = apps.get_model('auto_api', 'ApiInfoRelease').objects.using(alias)
    case_releases = apps.get_model('auto_api', 'ApiCaseRelease').objects.using(alias)
    info_releases.filter(status='deprecated').update(status='archived')
    case_releases.filter(status__in=('frozen', 'deprecated')).update(status='archived')


class Migration(migrations.Migration):
    dependencies = [('auto_api', '0061_api_info_frozen_status')]

    operations = [migrations.RunPython(unify_version_statuses, restore_archived_statuses)]
