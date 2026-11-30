from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock, patch

from django.test import SimpleTestCase
from sqlalchemy.dialects import mysql, postgresql

from src.apps.data_factory.enums import DataFactoryGeneratorTypeEnum
from src.apps.data_factory.exceptions import DataFactoryError
from src.apps.data_factory.models import DataFactoryField
from src.apps.data_factory.services.execution.generator import DataFactoryValueGenerator
from src.apps.data_factory.services.schema.discover import DataFactoryDiscover


class BitColumnDiscoveryTests(SimpleTestCase):
    @staticmethod
    def column(sql_type):
        return DataFactoryDiscover._normalize_column(
            {'name': 'is_enabled', 'type': sql_type, 'nullable': False, 'autoincrement': False},
            [], set(), 0,
        )

    def test_single_bit_mysql_type_is_boolean(self):
        for db_type in ('BIT(1)', 'bit(1)', 'BIT ( 1 )'):
            with self.subTest(db_type=db_type):
                self.assertEqual(DataFactoryDiscover.normalize_type(db_type), 'boolean')

    def test_mysql_reflection_preserves_bit_width(self):
        for sql_type in (mysql.BIT(), mysql.BIT(1)):
            with self.subTest(sql_type=repr(sql_type)):
                column = self.column(sql_type)
                self.assertEqual(column['db_type'], 'BIT(1)')
                self.assertEqual(column['platform_type'], 'boolean')

    def test_multibit_columns_are_not_coerced_to_boolean(self):
        for width in (2, 8, 16, 64):
            with self.subTest(width=width):
                column = self.column(mysql.BIT(width))
                self.assertEqual(column['db_type'], f'BIT({width})')
                self.assertEqual(column['platform_type'], 'string')
                self.assertNotEqual(DataFactoryDiscover.normalize_type(f'BIT({width})'), 'boolean')

    def test_postgres_bit_strings_keep_their_existing_semantics(self):
        for sql_type in (postgresql.BIT(1), postgresql.BIT(8), postgresql.BIT(varying=True)):
            with self.subTest(sql_type=repr(sql_type)):
                self.assertEqual(self.column(sql_type)['platform_type'], 'string')

    def test_batch_and_single_discovery_agree_on_mysql_bit_types(self):
        rows = [dict(TABLE_NAME='example', COLUMN_NAME='is_enabled', COLUMN_TYPE=f'bit({width})',
                     IS_NULLABLE='NO', COLUMN_KEY='', EXTRA='', COLUMN_DEFAULT=None,
                     CHARACTER_MAXIMUM_LENGTH=None, ORDINAL_POSITION=1) for width in (1, 8)]
        for row in rows:
            with self.subTest(db_type=row['COLUMN_TYPE']):
                connection = Mock()
                connection.execute.return_value.mappings.return_value = [row]
                engine = Mock()
                engine.connect.return_value = nullcontext(connection)
                with patch('src.apps.data_factory.services.schema.discover.DataFactoryDatasource.create_engine',
                           return_value=engine):
                    schema = DataFactoryDiscover.get_mysql_table_schemas(
                        SimpleNamespace(database_name='example'), ['example'],
                    )
                column = schema['example']['columns'][0]
                width = 1 if row['COLUMN_TYPE'] == 'bit(1)' else 8
                reflected = self.column(mysql.BIT(width))
                self.assertEqual(column['db_type'], reflected['db_type'])
                self.assertEqual(column['platform_type'], reflected['platform_type'])
                engine.dispose.assert_called_once()

    def test_single_bit_generator_preserves_boolean_without_length_failure(self):
        column = self.column(mysql.BIT(1))
        for value in (True, False):
            with self.subTest(value=value):
                field = DataFactoryField(
                    name='is_enabled', db_type=column['db_type'], platform_type=column['platform_type'],
                    nullable=False, max_length=column['max_length'],
                    generator_type=DataFactoryGeneratorTypeEnum.ENUM.value,
                    generator_config={'mode': 'fixed', 'value': value, 'values': [False, True]},
                )
                payload = DataFactoryValueGenerator.build_payload([field])
                self.assertIs(payload['is_enabled'], value)

    def test_string_length_protection_is_unchanged(self):
        field = DataFactoryField(name='example', platform_type='string', nullable=False, max_length=1,
                                 generator_type=DataFactoryGeneratorTypeEnum.FIXED.value,
                                 generator_config={'value': 'True'})
        with self.assertRaises(DataFactoryError):
            DataFactoryValueGenerator.build_payload([field])
