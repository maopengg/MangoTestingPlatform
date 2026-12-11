"""Backup, run the shipped relational migrations, verify, or restore a stopped database."""
import hashlib
import os
import json
from contextlib import nullcontext
from pathlib import Path
from django.core.management.base import BaseCommand, CommandError
from django.db import connections, DatabaseError
from django.db.migrations.executor import MigrationExecutor
from django.test.utils import override_settings
from scripts.maintenance.api_version_upgrade.backup import (
    create_backup, database_identity, inventory, restore_backup, verify_archive, write_json,
    PYTHON_INVENTORY, SQL_INVENTORY,
)
from scripts.maintenance.api_version_upgrade.scope import CURRENT_SCOPE

class Command(BaseCommand):
    help = '统一升级 Case/ApiInfo；默认只预览，必须停服并明确确认数据库后才执行'

    def progress(self, action, migration=None, *args, **kwargs):
        if action == 'apply_start':
            self.active_migration = f'{migration.app_label}.{migration.name}'
            if migration.name.endswith(('api_versions_guard', 'api_versions_convert', 'api_versions_verify')):
                self.stdout.write(f'阶段：{self.active_migration}')

    def add_arguments(self, parser):
        parser.add_argument('--database', default='default')
        parser.add_argument('--local-database', help='本机独立演练库，只允许 mango_api_upgrade_ 前缀')
        parser.add_argument('--defaults-file', help='本机演练使用的 MySQL client 配置，文件不进入备份')
        parser.add_argument('--local-results-dir', help='本机演练的结果对象镜像目录；不使用环境中的远端对象存储')
        parser.add_argument('--execute', action='store_true')
        parser.add_argument('--writes-paused', action='store_true', help='确认全部旧服务已停写并排空执行')
        parser.add_argument('--confirm-database')
        parser.add_argument('--backup-dir')
        parser.add_argument('--inventory-algorithm', choices=[PYTHON_INVENTORY,SQL_INVENTORY], default=PYTHON_INVENTORY,
                            help='大库可使用 MySQL 端 JSON/SHA256 数据指纹，避免传回完整记录')
        parser.add_argument('--resume', help='失败后续跑，传入原 manifest.json')
        parser.add_argument('--preserve-historical-evidence', action='store_true',
                            help='旧执行证据保留原文并标记，不改写历史结果文件或复用为新版本验证')
        parser.add_argument('--batch-configurations', action='store_true',
                            help='停写目标库使用有界批量读写；不改变版本绑定和逐字段校验')
        parser.add_argument('--final-inventory', action='store_true',
                            help='结构迁移已全部完成时，仅补跑最终表指纹；需原 --resume 备份')
        parser.add_argument('--restore', help='恢复原库，传入 manifest.json；覆盖整个目标库')

    def connection(self, options):
        if not options['local_database']:
            return connections[options['database']]
        name = options['local_database']
        if not name.startswith('mango_api_upgrade_') or not name.replace('_', '').isalnum():
            raise CommandError('演练库名称必须是 mango_api_upgrade_ 前缀的简单标识符')
        if not options['defaults_file'] or not Path(options['defaults_file']).is_file():
            raise CommandError('本机演练需要现有 --defaults-file')
        import configparser
        config = configparser.ConfigParser(interpolation=None)
        config.read(options['defaults_file'])
        host = config.get('client', 'host', fallback='localhost').strip('"\'')
        if host not in ('localhost', '127.0.0.1', '::1'):
            raise CommandError('本机演练禁止远端 MySQL 配置')
        connections.databases['api_versions_local'] = {
            'ENGINE': 'src.common.database.mysql', 'NAME': name, 'USER': '', 'PASSWORD': '',
            'HOST': '', 'PORT': '', 'OPTIONS': {'read_default_file': str(Path(options['defaults_file']).resolve())},
            'TIME_ZONE': None, 'AUTOCOMMIT': True, 'ATOMIC_REQUESTS': False, 'CONN_MAX_AGE': 0,
            'CONN_HEALTH_CHECKS': False, 'TEST': {},
        }
        connection = connections['api_versions_local']
        with connection.cursor() as cursor:
            cursor.execute('SELECT @@hostname')
        return connection

    def handle(self, *args, **options):
        if options['resume'] and options['restore']:
            raise CommandError('--resume 和 --restore 不能同时使用')
        if options.get('final_inventory') and (not options['resume'] or options['restore']):
            raise CommandError('--final-inventory 需要原 --resume 备份，且不能与恢复同时使用')
        connection = self.connection(options)
        if connection.vendor != 'mysql':
            raise CommandError('统一备份/恢复命令当前支持 MySQL；其他引擎不能静默跳过备份')
        identity = database_identity(connection)
        if not options['execute']:
            executor = MigrationExecutor(connection, progress_callback=self.progress)
            plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
            self.stdout.write(str({'database': identity['database'],
                'pending': [f'{item.app_label}.{item.name}' for item, backwards in plan],
                'configuration_scope': CURRENT_SCOPE, 'writes': False}))
            return
        if not options['writes_paused'] or options['confirm_database'] != identity['database']:
            raise CommandError('执行前必须停服，传 --writes-paused 及准确的 --confirm-database')
        lock = 'mango-api-upgrade-' + hashlib.sha256(str(identity).encode()).hexdigest()[:40]
        with connection.cursor() as cursor:
            cursor.execute('SELECT GET_LOCK(%s,0)', [lock])
            if cursor.fetchone()[0] != 1:
                raise CommandError('该数据库已有升级/恢复进程')
        try:
            if options['restore']:
                result = restore_backup(connection, options['restore'])
                write_json(Path(options['restore']).parent / 'restore-result.json', result)
                self.stdout.write(self.style.SUCCESS(str(result)))
                return
            executor = MigrationExecutor(connection, progress_callback=self.progress)
            if executor.loader.detect_conflicts():
                raise CommandError('迁移图存在分支冲突，请先核对安装版本；工具不会自动合并迁移')
            targets = executor.loader.graph.leaf_nodes()
            pending = executor.migration_plan(targets)
            if options.get('final_inventory') and pending:
                raise CommandError('结构迁移尚未完成；请先按普通续跑流程处理，不能只计算最终指纹')
            if not pending:
                if options.get('final_inventory'):
                    manifest = Path(options['resume']).resolve()
                    backup = verify_archive(manifest)
                    if {key: backup[key] for key in identity} != identity:
                        raise CommandError('验收备份与目标数据库不一致')
                    result = {'success':True,**identity,'applied':[], 'configuration_scope':CURRENT_SCOPE,
                        'final_inventory_only':True,'tables':inventory(connection,backup.get('inventory_algorithm',PYTHON_INVENTORY))}
                    write_json(manifest.parent/'upgrade-result.json',result)
                    self.stdout.write('最终表指纹已完成；未重复执行迁移，未启动服务')
                    return
                self.stdout.write('无待执行迁移；未创建备份、未改库')
                return
            inventory_algorithm = options.get('inventory_algorithm',PYTHON_INVENTORY)
            if options['resume']:
                manifest = Path(options['resume']).resolve()
                backup = verify_archive(manifest)
                inventory_algorithm = backup.get('inventory_algorithm',PYTHON_INVENTORY)
                if {key: backup[key] for key in identity} != identity:
                    raise RuntimeError('续跑备份与目标数据库不一致')
                failure_path = manifest.parent / 'upgrade-failure.json'
                if failure_path.is_file():
                    failed_phase = str(json.loads(failure_path.read_text()).get('migration') or '')
                    if failed_phase.endswith(('api_versions_expand', 'api_versions_contract')) and (
                            inventory(connection, backup.get('inventory_algorithm',PYTHON_INVENTORY)) != backup['tables']):
                        raise CommandError('上次在 DDL 阶段失败，可能存在部分结构变更；请先 --restore 恢复整库备份，再重跑')
            else:
                if not options['backup_dir']:
                    raise CommandError('首次升级必须提供新的 --backup-dir')
                manifest = create_backup(connection, options['backup_dir'], options.get('inventory_algorithm',PYTHON_INVENTORY))
            original = {key: os.environ.get(key) for key in
                ('MANGO_API_VERSIONS_BACKUP_MANIFEST', 'MANGO_API_VERSIONS_WRITES_PAUSED',
                 'MANGO_API_VERSIONS_PRESERVE_HISTORICAL_EVIDENCE','MANGO_API_VERSIONS_BATCH_CONFIGURATIONS')}
            os.environ['MANGO_API_VERSIONS_BACKUP_MANIFEST'] = str(manifest)
            os.environ['MANGO_API_VERSIONS_WRITES_PAUSED'] = '1'
            if options.get('preserve_historical_evidence'):
                os.environ['MANGO_API_VERSIONS_PRESERVE_HISTORICAL_EVIDENCE'] = '1'
            else:
                os.environ.pop('MANGO_API_VERSIONS_PRESERVE_HISTORICAL_EVIDENCE', None)
            if options.get('batch_configurations'):
                os.environ['MANGO_API_VERSIONS_BATCH_CONFIGURATIONS'] = '1'
            else:
                os.environ.pop('MANGO_API_VERSIONS_BATCH_CONFIGURATIONS',None)
            # Some shipped historical RunPython functions use .objects without
            # .using(). Bind them to the operator-selected DB, never the profile DB.
            original_default = connections['default']
            connections['default'] = connection
            try:
                self.stdout.write(f'备份已验证：{manifest}；开始执行发行版 migration 包')
                storage = override_settings(STORAGES={'default': {
                    'BACKEND': 'django.core.files.storage.FileSystemStorage',
                    'OPTIONS': {'location': str(Path(options.get('local_results_dir') or
                        manifest.parent / 'result-objects').resolve())},
                }}) if options['local_database'] else nullcontext()
                with storage:
                    executor.migrate(targets)
                self.active_migration = 'post_migration_inventory'
                result = {'success': True, **identity, 'applied': [f'{item.app_label}.{item.name}' for item, _ in pending],
                    'configuration_scope': CURRENT_SCOPE, 'tables': inventory(connection, inventory_algorithm)}
                write_json(manifest.parent / 'upgrade-result.json', result)
                self.stdout.write(self.style.SUCCESS('升级完成；配置转换及关联校验通过，服务尚未自动启动'))
            except Exception as error:
                write_json(manifest.parent / 'upgrade-failure.json', {'success': False,
                    'exception_type': type(error).__name__,
                    'migration': getattr(self, 'active_migration', None),
                    'message': str(error)[:2000] if type(error) is RuntimeError else
                        '数据库或未知异常；未记录原始 SQL/数据。请核对最后已应用 migration 并保持停服。',
                    'driver_code': error.args[0] if error.args and type(error.args[0]) is int else None})
                raise CommandError(f'升级停止，旧备份保留；诊断见 {manifest.parent / "upgrade-failure.json"}') from error
            finally:
                connections['default'] = original_default
                for key, value in original.items():
                    if value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = value
        finally:
            try:
                with connection.cursor() as cursor:
                    cursor.execute('SELECT RELEASE_LOCK(%s)', [lock])
            except DatabaseError:
                # A disconnected session already releases GET_LOCK; do not mask
                # the original migration/verification error with RELEASE_LOCK.
                connection.close()
