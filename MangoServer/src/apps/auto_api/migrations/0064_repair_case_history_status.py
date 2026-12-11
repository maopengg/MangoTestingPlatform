from django.db import migrations


def repair_case_history_status(apps, schema_editor):
    releases = apps.get_model('auto_api', 'ApiCaseRelease').objects.using(schema_editor.connection.alias)
    releases.filter(status='frozen', version_no__isnull=False).update(status='deprecated')


class Migration(migrations.Migration):
    dependencies = [('auto_api', '0063_api_info_version_actors')]

    operations = [
        migrations.RunPython(repair_case_history_status, reverse_code=migrations.RunPython.noop),
    ]
