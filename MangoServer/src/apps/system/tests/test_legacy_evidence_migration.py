from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from scripts.maintenance.api_version_upgrade.evidence import preserve_rows, preserve_execution_history
from scripts.maintenance.api_version_upgrade.convert import CaseConversion


class LegacyEvidenceMigrationTests(SimpleTestCase):
    def test_bulk_ids_respect_persistent_high_water(self):
        from scripts.maintenance.api_version_upgrade.batch import Ids
        connection,rows = MagicMock(),MagicMock()
        connection.cursor.return_value.__enter__.return_value.fetchone.return_value = (1000,)
        rows.aggregate.return_value = {'value':50}
        rows.model._meta.db_table = 'fixture'
        ids = Ids(connection)
        self.assertEqual([ids.take(rows),ids.take(rows)],[1000,1001])
        rows.aggregate.assert_called_once()

    def test_bulk_groups_bound_payload_size_without_loading_deferred_fields(self):
        from scripts.maintenance.api_version_upgrade.batch import groups
        rows = [SimpleNamespace(id=index,payload='x'*(3*1024*1024))for index in range(3)]
        self.assertEqual([len(batch)for batch in groups(rows)],[1,1,1])

    def test_bulk_headers_preserve_string_identity_and_exact_values(self):
        from scripts.maintenance.api_version_upgrade.batch import BatchHeaders
        headers = BatchHeaders.__new__(BatchHeaders)
        headers.assets = {1:SimpleNamespace(pk=1,project_product_id=5,key='X-Test',value='value',status=0)}
        headers.pending = []
        self.assertEqual(headers.normalize(5,['1'],{'X-Test':'value'}),['1'])
        self.assertEqual(headers.pending,[])

    def connection(self):
        connection = MagicMock()
        connection.ops.quote_name.side_effect = lambda name: f'`{name}`'
        connection.cursor.return_value.__enter__.return_value.fetchone.return_value = (0,)
        return connection

    def test_original_payload_and_storage_identity_are_not_update_targets(self):
        connection = self.connection()
        preserve_rows(connection, 'execution_result', 'source_snapshot', 'revision_id', 'release_id', 'fixture-backup')
        sql, parameters = connection.cursor.return_value.__enter__.return_value.execute.call_args.args
        assignments = sql.split(' SET ', 1)[1].split(' WHERE ', 1)[0]
        for field in ['result_data','result_object_key','result_size','result_checksum','status','error_message']:
            self.assertNotIn(field+'=', assignments)
        self.assertIn('revision_id`=NULL', assignments)
        self.assertIn('release_id`=NULL', assignments)
        self.assertIn('legacy_api_version', sql)
        self.assertIn('configuration_migrated', sql)
        self.assertEqual(parameters, ['fixture-backup','fixture-backup'])

    def test_history_mode_never_reads_or_writes_objects(self):
        converter = CaseConversion.__new__(CaseConversion)
        converter.connection, converter.backup = self.connection(), 'fixture-backup'
        with patch.dict('os.environ', {'MANGO_API_VERSIONS_PRESERVE_HISTORICAL_EVIDENCE':'1'}), patch(
                'scripts.maintenance.api_version_upgrade.convert.default_storage') as storage:
            converter.convert_evidence()
            storage.open.assert_not_called()
            storage.save.assert_not_called()

    def test_invalid_metadata_stops_before_any_update(self):
        connection = self.connection()
        cursor = connection.cursor.return_value.__enter__.return_value
        cursor.fetchone.return_value = (1,)
        with self.assertRaisesMessage(RuntimeError, '元数据不是对象'):
            preserve_execution_history(connection, 'fixture-backup')
        self.assertEqual(cursor.execute.call_count, 1)
