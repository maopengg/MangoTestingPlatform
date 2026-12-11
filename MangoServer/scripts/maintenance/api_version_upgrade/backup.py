"""Verified MySQL backup/restore. Credentials are kept out of argv and reports."""
from contextlib import contextmanager
import gzip
import hashlib
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
from pymysql.cursors import SSCursor

FORMAT = 'mango-api-versions-backup-v1'
SQL_INVENTORY_FORMAT = 'mango-api-versions-backup-v2'
PYTHON_INVENTORY = 'python-sha256-sum-v1'
SQL_INVENTORY = 'mysql-json-sha256-sum-v1'

def digest_file(path):
    value = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()

def write_json(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + '.tmp')
    with temporary.open('w', encoding='utf-8') as stream:
        os.chmod(temporary, 0o600)
        json.dump(value, stream, ensure_ascii=False, indent=2)
        stream.flush()
        os.fsync(stream.fileno())
    temporary.replace(path)

def database_identity(connection):
    config = connection.settings_dict
    with connection.cursor() as cursor:
        cursor.execute('SELECT @@server_uuid')
        uuid = cursor.fetchone()[0]
    return {'server_uuid': uuid, 'database': config['NAME']}

def inventory(connection, algorithm=PYTHON_INVENTORY):
    if algorithm == SQL_INVENTORY:
        return sql_inventory(connection)
    if algorithm != PYTHON_INVENTORY:
        raise RuntimeError('不支持的备份数据指纹算法')
    result = {}
    connection.ensure_connection()
    with connection.cursor() as cursor:
        tables = sorted(connection.introspection.table_names(cursor))
    for table in tables:
        with connection.cursor() as cursor:
            quoted = connection.ops.quote_name(table)
            cursor.execute(f'SHOW CREATE TABLE {quoted}')
            schema = cursor.fetchone()[1]
            # mysqldump can make an inherited charset explicit. COLLATE already
            # determines that charset, so this is not a structural difference.
            schema = re.sub(r' CHARACTER SET [A-Za-z0-9_]+(?= COLLATE )', '', schema)
        # Django's ordinary MySQL cursor buffers the full table even with
        # fetchmany; historical execution tables can be many GiB.
        with connection.connection.cursor(SSCursor) as cursor:
            cursor.execute(f'SELECT * FROM {quoted}')
            names = [column[0] for column in cursor.description]
            count, total = 0, 0
            while True:
                batch = cursor.fetchmany(500)
                if not batch:
                    break
                for row in batch:
                    value = json.dumps(dict(zip(names, row)), ensure_ascii=False, sort_keys=True,
                        default=lambda x: {'bytes': bytes(x).hex()} if isinstance(x, (bytes, memoryview)) else str(x),
                        separators=(',', ':')).encode()
                    total = (total + int(hashlib.sha256(value).hexdigest(), 16)) % (1 << 256)
                    count += 1
            result[table] = {'count': count, 'data_sha256_sum': f'{total:064x}',
                'schema_sha256': hashlib.sha256(schema.encode()).hexdigest()}
    return result


def sql_inventory(connection):
    """Hash all row values on MySQL; no large records leave the server."""
    result = {}
    with connection.cursor() as cursor:
        tables = sorted(connection.introspection.table_names(cursor))
        for table in tables:
            quoted = connection.ops.quote_name(table)
            cursor.execute(f'SHOW CREATE TABLE {quoted}')
            schema = re.sub(r' CHARACTER SET [A-Za-z0-9_]+(?= COLLATE )', '', cursor.fetchone()[1])
            cursor.execute('SELECT COLUMN_NAME,DATA_TYPE FROM information_schema.COLUMNS '
                           'WHERE TABLE_SCHEMA=DATABASE() AND TABLE_NAME=%s ORDER BY ORDINAL_POSITION',[table])
            columns = cursor.fetchall()
            expressions = []
            for name, kind in columns:
                column = connection.ops.quote_name(name)
                expressions.append(f'TO_BASE64({column})' if kind in
                    {'binary','varbinary','tinyblob','blob','mediumblob','longblob','bit'} else column)
            digest = 'SHA2(CAST(JSON_ARRAY('+','.join(expressions)+') AS CHAR CHARACTER SET utf8mb4),256)'
            sums = [f'SUM(CAST(CONV(SUBSTRING(digest,{offset},16),16,10) AS DECIMAL(65,0)))'
                    for offset in (1,17,33,49)]
            cursor.execute('SELECT /*+ NO_MERGE(fingerprints) */ COUNT(*),COUNT(digest),'+','.join(sums)+
                           f' FROM (SELECT {digest} AS digest FROM {quoted}) AS fingerprints')
            count, hashed, *totals = cursor.fetchone()
            if count != hashed:
                raise RuntimeError(f'备份数据指纹计算失败：{table}')
            result[table]={'count':count,'data_sha256_sum':''.join(f'{int(total or 0)%(1<<64):016x}'for total in totals),
                           'schema_sha256':hashlib.sha256(schema.encode()).hexdigest()}
    return result

@contextmanager
def mysql_options(connection):
    options = connection.settings_dict
    default_file = options.get('OPTIONS', {}).get('read_default_file')
    if default_file:
        yield f'--defaults-extra-file={default_file}'
        return
    def escape(value):
        return str(value).replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n')
    with tempfile.TemporaryDirectory(prefix='mango-upgrade-auth-') as folder:
        path = Path(folder) / 'client.cnf'
        with path.open('w') as stream:
            os.chmod(path, 0o600)
            stream.write('[client]\n')
            for key, value in [('user', options['USER']), ('password', options['PASSWORD']),
                               ('host', options['HOST']), ('port', options['PORT'] or 3306)]:
                stream.write(f'{key}="{escape(value)}"\n')
        yield f'--defaults-extra-file={path}'

def check_clients():
    for command in ('mysql', 'mysqldump'):
        if not shutil.which(command):
            raise RuntimeError(f'缺少 {command}，请先安装与目标数据库兼容的 MySQL 客户端')

def check_database_objects(connection):
    database = connection.settings_dict['NAME']
    with connection.cursor() as cursor:
        for catalog, owner in (('VIEWS', 'TABLE_SCHEMA'), ('TRIGGERS', 'TRIGGER_SCHEMA'),
                               ('ROUTINES', 'ROUTINE_SCHEMA'), ('EVENTS', 'EVENT_SCHEMA')):
            cursor.execute(f'SELECT COUNT(*) FROM information_schema.{catalog} WHERE {owner}=%s', [database])
            if cursor.fetchone()[0]:
                raise RuntimeError(f'数据库含额外 {catalog} 对象，需 DBA 核对专用备份/恢复方案；未改库')
        cursor.execute('SELECT COUNT(*) FROM information_schema.KEY_COLUMN_USAGE WHERE '
            '(TABLE_SCHEMA=%s AND REFERENCED_TABLE_SCHEMA IS NOT NULL AND REFERENCED_TABLE_SCHEMA<>%s) OR '
            '(TABLE_SCHEMA<>%s AND REFERENCED_TABLE_SCHEMA=%s)', [database] * 4)
        if cursor.fetchone()[0]:
            raise RuntimeError('存在跨数据库外键，拒绝自动整库升级/恢复')

def verify_archive(manifest_path):
    path = Path(manifest_path).resolve()
    value = json.loads(path.read_text())
    if value.get('format') not in (FORMAT, SQL_INVENTORY_FORMAT):
        raise RuntimeError('不是受支持的统一升级备份')
    if value.get('format') == SQL_INVENTORY_FORMAT and value.get('inventory_algorithm') != SQL_INVENTORY:
        raise RuntimeError('备份指纹算法与格式不匹配')
    archive = path.parent / 'database.sql.gz'
    if digest_file(archive) != value.get('gzip_sha256'):
        raise RuntimeError('备份校验和不一致，拒绝升级或恢复')
    digest = hashlib.sha256()
    with gzip.open(archive, 'rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    if digest.hexdigest() != value.get('sql_sha256'):
        raise RuntimeError('解压备份校验失败')
    return value

def create_backup(connection, directory, algorithm=PYTHON_INVENTORY):
    check_clients()
    check_database_objects(connection)
    directory = Path(directory).resolve()
    directory.mkdir(mode=0o700, parents=True, exist_ok=False)
    before = inventory(connection, algorithm)
    archive = directory / 'database.sql.gz'
    partial = directory / 'database.sql.gz.partial'
    digest = hashlib.sha256()
    with mysql_options(connection) as options, partial.open('wb') as raw, tempfile.TemporaryFile() as errors:
        os.chmod(partial, 0o600)
        command = ['mysqldump', options, '--single-transaction', '--quick', '--hex-blob',
            '--no-tablespaces', '--set-gtid-purged=OFF', '--skip-lock-tables', connection.settings_dict['NAME']]
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=errors)
        try:
            with gzip.GzipFile(fileobj=raw, mode='wb') as compressed:
                for block in iter(lambda: process.stdout.read(1024 * 1024), b''):
                    digest.update(block)
                    compressed.write(block)
            if process.wait() != 0:
                raise RuntimeError('mysqldump 失败，未进入结构迁移；请检查客户端权限和版本')
        finally:
            process.stdout.close()
            if process.poll() is None:
                process.kill()
                process.wait()
    after = inventory(connection, algorithm)
    if before != after:
        raise RuntimeError('备份期间发生写入或结构变化，请停写后重新备份')
    partial.replace(archive)
    manifest = {'format': SQL_INVENTORY_FORMAT if algorithm == SQL_INVENTORY else FORMAT,
        'inventory_algorithm':algorithm, **database_identity(connection), 'tables': before,
        'gzip_sha256': digest_file(archive), 'sql_sha256': digest.hexdigest()}
    path = directory / 'manifest.json'
    write_json(path, manifest)
    verify_archive(path)
    return path

def require_verified_backup(connection):
    path = os.environ.get('MANGO_API_VERSIONS_BACKUP_MANIFEST')
    if not path or os.environ.get('MANGO_API_VERSIONS_WRITES_PAUSED') != '1':
        raise RuntimeError('请停写后通过 upgrade_api_versions 命令升级；不能直接迁移有数据的旧库')
    value = verify_archive(path)
    if database_identity(connection) != {key: value[key] for key in ('server_uuid', 'database')}:
        raise RuntimeError('备份不是当前数据库，拒绝继续')
    return value

def restore_backup(connection, manifest_path):
    check_clients()
    value = verify_archive(manifest_path)
    if database_identity(connection) != {key: value[key] for key in ('server_uuid', 'database')}:
        raise RuntimeError('只允许恢复到原数据库；请另行使用备份创建克隆库')
    check_database_objects(connection)
    # Callers hold the advisory lock and require an exact database confirmation.
    tables = connection.introspection.table_names()
    with connection.cursor() as cursor:
        cursor.execute('SET FOREIGN_KEY_CHECKS=0')
        try:
            for table in tables:
                cursor.execute(f'DROP TABLE {connection.ops.quote_name(table)}')
        finally:
            cursor.execute('SET FOREIGN_KEY_CHECKS=1')
    with mysql_options(connection) as options, gzip.open(Path(manifest_path).parent / 'database.sql.gz', 'rb') as source, tempfile.TemporaryFile() as errors:
        process = subprocess.Popen(['mysql', options, '--binary-mode', connection.settings_dict['NAME']],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errors)
        try:
            for block in iter(lambda: source.read(1024 * 1024), b''):
                process.stdin.write(block)
            process.stdin.close()
            if process.wait() != 0:
                raise RuntimeError('恢复导入失败；备份文件仍保留，请保持停服')
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
    actual = inventory(connection, value.get('inventory_algorithm', PYTHON_INVENTORY))
    if actual != value['tables']:
        raise RuntimeError('恢复后结构或数据校验不一致，请保持停服')
    return {'restored': True, 'table_count': len(actual), 'verified': True}
