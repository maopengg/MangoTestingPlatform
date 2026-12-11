import django.db.models.deletion
from django.db import migrations, models


class AddActorFieldIfMissing(migrations.AddField):
    """Resume after a MySQL ALTER TABLE committed before the migration was recorded."""

    def database_forwards(self, app_label, schema_editor, from_state, to_state):
        model = to_state.apps.get_model(app_label, self.model_name)
        connection = schema_editor.connection
        if not self.allow_migrate_model(connection.alias, model):
            return
        if schema_editor.collect_sql:
            return super().database_forwards(app_label, schema_editor, from_state, to_state)

        field = model._meta.get_field(self.name)
        table = model._meta.db_table
        with connection.cursor() as cursor:
            columns = connection.introspection.get_table_description(cursor, table)
            existing = next((column for column in columns if column.name == field.column), None)
            if existing is not None:
                target = (field.target_field.model._meta.db_table, field.target_field.column)
                constraints = connection.introspection.get_constraints(cursor, table)
                foreign_keys = {
                    constraint['foreign_key'] for constraint in constraints.values()
                    if constraint['foreign_key'] and list(constraint['columns']) == [field.column]
                }
                if existing.null_ok and foreign_keys == {target}:
                    return
                raise RuntimeError(f'{table}.{field.column} 已存在，但不是预期的可空用户外键；请核对表结构后续跑')
        super().database_forwards(app_label, schema_editor, from_state, to_state)


class Migration(migrations.Migration):
    dependencies = [('auto_api', '0062_unify_version_statuses')]

    operations = [
        AddActorFieldIfMissing(
            model_name='apiinforelease',
            name='created_by',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                    related_name='+', to='auto_user.user', verbose_name='创建人'),
        ),
        AddActorFieldIfMissing(
            model_name='apiinforelease',
            name='updated_by',
            field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL,
                                    related_name='+', to='auto_user.user', verbose_name='编辑人'),
        ),
    ]
