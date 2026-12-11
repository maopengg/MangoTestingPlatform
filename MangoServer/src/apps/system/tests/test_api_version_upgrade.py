"""Safety boundaries of the offline operator command; no business DB is used."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from django.core.management.base import CommandError
from django.db import connections
from django.test import SimpleTestCase
from src.apps.system.management.commands.upgrade_api_versions import Command
from scripts.maintenance.api_version_upgrade.backup import restore_backup, verify_archive, write_json, digest_file, FORMAT

class ApiVersionUpgradeSafetyTests(SimpleTestCase):
    def test_connection_loss_during_unlock_does_not_mask_finished_command(self):
        from django.db import DatabaseError
        selected = MagicMock(vendor='mysql')
        cursor = selected.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = (1,)
        def execute(sql, *args):
            if 'RELEASE_LOCK' in sql:
                raise DatabaseError('fixture disconnect')
        cursor.execute.side_effect = execute
        executor = MagicMock()
        executor.loader.detect_conflicts.return_value = {}
        executor.migration_plan.return_value = []
        with patch.object(Command,'connection',return_value=selected), patch(
                'src.apps.system.management.commands.upgrade_api_versions.database_identity',
                return_value={'database':'fixture','server_uuid':'fixture'}), patch(
                'src.apps.system.management.commands.upgrade_api_versions.MigrationExecutor',return_value=executor):
            Command().handle(**self.options())
        selected.close.assert_called_once()

    def test_final_inventory_cannot_skip_pending_schema_migrations(self):
        selected = MagicMock(vendor='mysql')
        selected.cursor.return_value.__enter__.return_value.fetchone.return_value = (1,)
        executor = MagicMock()
        executor.loader.detect_conflicts.return_value = {}
        executor.migration_plan.return_value = [(SimpleNamespace(app_label='fixture',name='pending'),False)]
        options = self.options()
        options.update(final_inventory=True,resume='/fixture/manifest.json')
        with patch.object(Command,'connection',return_value=selected), patch(
                'src.apps.system.management.commands.upgrade_api_versions.database_identity',
                return_value={'database':'fixture','server_uuid':'fixture'}), patch(
                'src.apps.system.management.commands.upgrade_api_versions.MigrationExecutor',return_value=executor), patch(
                'src.apps.system.management.commands.upgrade_api_versions.verify_archive') as verify:
            with self.assertRaisesMessage(CommandError,'结构迁移尚未完成'):
                Command().handle(**options)
        executor.migrate.assert_not_called()
        verify.assert_not_called()

    def test_large_inventory_uses_unbuffered_data_cursor(self):
        from pymysql.cursors import SSCursor
        from scripts.maintenance.api_version_upgrade.backup import inventory
        connection = MagicMock()
        connection.introspection.table_names.return_value = ['fixture']
        connection.ops.quote_name.return_value = '`fixture`'
        metadata = connection.cursor.return_value.__enter__.return_value
        metadata.fetchone.return_value = ('fixture', 'CREATE TABLE fixture (id bigint)')
        stream = connection.connection.cursor.return_value.__enter__.return_value
        stream.description = [('id',)]
        stream.fetchmany.side_effect = [[(1,)], [(2,)], []]
        result = inventory(connection)
        connection.ensure_connection.assert_called_once()
        connection.connection.cursor.assert_called_once_with(SSCursor)
        self.assertEqual(result['fixture']['count'], 2)
        self.assertEqual(stream.fetchmany.call_count, 3)
        stream.fetchall.assert_not_called()

    def test_generated_column_comment_follows_expression_without_being_lost(self):
        from src.common.database.mysql.schema import DatabaseSchemaEditor as UpgradeMySQLSchemaEditor
        from django.db.backends.mysql.schema import DatabaseSchemaEditor
        editor = object.__new__(UpgradeMySQLSchemaEditor)
        editor.connection = SimpleNamespace(features=SimpleNamespace(supports_comments_inline=True))
        editor._comment_sql = lambda value: f"COMMENT '{value}'"
        field = SimpleNamespace(generated=True, db_comment='marker')
        with patch.object(DatabaseSchemaEditor, '_iter_column_sql', return_value=iter([
                'smallint', 'GENERATED ALWAYS AS (1) STORED'])):
            result = list(editor._iter_column_sql('smallint', [], None, field, {}, False))
        self.assertEqual(result, ['smallint', 'GENERATED ALWAYS AS (1) STORED', "COMMENT 'marker'"])

    def options(self, **changes):
        return dict(database='default', local_database=None, defaults_file=None, execute=True,
            writes_paused=True, confirm_database='fixture', backup_dir='fixture-backup',
            resume=None, restore=None, **changes)

    def test_local_database_name_is_checked_before_any_connection(self):
        for name in ('dev_mango_platform_fixture', 'test_mango_platform_fixture', 'mango_api_upgrade_;DROP'):
            with self.subTest(name=name), self.assertRaises(CommandError):
                Command().connection({'local_database': name, 'defaults_file': 'missing'})

    def test_remote_defaults_file_is_rejected_before_connection(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'client.cnf'
            path.write_text('[client]\nhost=db.example.com\n')
            with self.assertRaisesMessage(CommandError, '禁止远端'):
                Command().connection({'local_database': 'mango_api_upgrade_fixture', 'defaults_file': str(path)})

    def test_confirmation_is_required_before_dump_or_restore(self):
        connection = SimpleNamespace(vendor='mysql')
        with patch.object(Command, 'connection', return_value=connection), patch(
                'src.apps.system.management.commands.upgrade_api_versions.database_identity',
                return_value={'server_uuid': 'fixture', 'database': 'fixture'}), patch(
                'src.apps.system.management.commands.upgrade_api_versions.restore_backup') as restore:
            options = self.options()
            options['confirm_database'] = 'different'
            with self.assertRaises(CommandError):
                Command().handle(**options)
            restore.assert_not_called()

    def test_legacy_default_queries_are_bound_to_selected_db_and_restored_after_failure(self):
        selected = MagicMock()
        selected.vendor = 'mysql'
        selected.cursor.return_value.__enter__.return_value.fetchone.return_value = (1,)
        original = connections['default']
        executor = MagicMock()
        executor.loader.detect_conflicts.return_value = {}
        executor.migration_plan.return_value = [(SimpleNamespace(app_label='auto_api', name='fixture'), False)]
        def fail(_targets):
            self.assertIs(connections['default'], selected)
            raise RuntimeError('fixture interruption')
        executor.migrate.side_effect = fail
        with patch.object(Command, 'connection', return_value=selected), patch(
                'src.apps.system.management.commands.upgrade_api_versions.database_identity',
                return_value={'server_uuid': 'fixture', 'database': 'fixture'}), patch(
                'src.apps.system.management.commands.upgrade_api_versions.MigrationExecutor', return_value=executor), patch(
                'src.apps.system.management.commands.upgrade_api_versions.create_backup',
                return_value=Path('/fixture/manifest.json')), patch(
                'src.apps.system.management.commands.upgrade_api_versions.write_json'):
            with self.assertRaises(CommandError):
                Command().handle(**self.options())
        self.assertIs(connections['default'], original)
        executor.migrate.assert_called_once()

    def test_corrupt_backup_is_rejected_before_any_restore_sql(self):
        with TemporaryDirectory() as folder:
            archive = Path(folder) / 'database.sql.gz'
            archive.write_bytes(b'not-a-valid-gzip')
            manifest = Path(folder) / 'manifest.json'
            write_json(manifest, {'format': FORMAT, 'gzip_sha256': 'invalid'})
            connection = MagicMock()
            with self.assertRaisesMessage(RuntimeError, '校验和'), patch(
                    'scripts.maintenance.api_version_upgrade.backup.check_clients'):
                restore_backup(connection, manifest)
            connection.cursor.assert_not_called()

    def test_wrong_destination_is_rejected_before_dropping_tables(self):
        with patch('scripts.maintenance.api_version_upgrade.backup.check_clients'), patch(
                'scripts.maintenance.api_version_upgrade.backup.verify_archive',
                return_value={'server_uuid': 'origin', 'database': 'source'}), patch(
                'scripts.maintenance.api_version_upgrade.backup.database_identity',
                return_value={'server_uuid': 'other', 'database': 'destination'}):
            connection = MagicMock()
            with self.assertRaisesMessage(RuntimeError, '原数据库'):
                restore_backup(connection, '/fixture/manifest.json')
            connection.introspection.table_names.assert_not_called()

    def test_resume_after_partial_ddl_requires_verified_restore(self):
        identity = {'server_uuid': 'fixture', 'database': 'fixture'}
        baseline = {'table': {'count': 1}}
        for actual, allowed in (({}, False), (baseline, True)):
            with self.subTest(restored=allowed), TemporaryDirectory() as folder:
                manifest = Path(folder) / 'manifest.json'
                write_json(Path(folder) / 'upgrade-failure.json', {
                    'migration': 'auto_api.0060_api_versions_contract'})
                selected = MagicMock()
                selected.vendor = 'mysql'
                selected.cursor.return_value.__enter__.return_value.fetchone.return_value = (1,)
                executor = MagicMock()
                executor.loader.detect_conflicts.return_value = {}
                executor.migration_plan.return_value = [(SimpleNamespace(app_label='auto_api', name='fixture'), False)]
                options = self.options()
                options['resume'] = str(manifest)
                with patch.object(Command, 'connection', return_value=selected), patch(
                        'src.apps.system.management.commands.upgrade_api_versions.database_identity', return_value=identity), patch(
                        'src.apps.system.management.commands.upgrade_api_versions.MigrationExecutor', return_value=executor), patch(
                        'src.apps.system.management.commands.upgrade_api_versions.verify_archive',
                        return_value={**identity, 'tables': baseline}), patch(
                        'src.apps.system.management.commands.upgrade_api_versions.inventory', return_value=actual), patch(
                        'src.apps.system.management.commands.upgrade_api_versions.write_json'):
                    if allowed:
                        Command().handle(**options)
                        executor.migrate.assert_called_once()
                    else:
                        with self.assertRaisesMessage(CommandError, 'DDL 阶段失败'):
                            Command().handle(**options)
                        executor.migrate.assert_not_called()
