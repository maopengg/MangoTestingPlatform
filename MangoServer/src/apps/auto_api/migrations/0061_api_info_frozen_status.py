from django.db import migrations


def freeze_unnumbered_releases(apps, schema_editor):
    releases = apps.get_model('auto_api', 'ApiInfoRelease').objects.using(schema_editor.connection.alias)
    releases.filter(status='archived', version_no__isnull=True).update(status='frozen')


def restore_unnumbered_archives(apps, schema_editor):
    releases = apps.get_model('auto_api', 'ApiInfoRelease').objects.using(schema_editor.connection.alias)
    releases.filter(status='frozen', version_no__isnull=True).update(status='archived')


class Migration(migrations.Migration):
    dependencies = [('auto_api', '0060_api_versions_contract')]

    operations = [migrations.RunPython(freeze_unnumbered_releases, restore_unnumbered_archives)]
