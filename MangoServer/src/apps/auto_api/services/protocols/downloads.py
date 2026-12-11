"""每次下载独占目录；进程持有文件锁，异常退出后只能回收已失去持有者的目录。"""
import os
import re
import logging
import threading
import time
import mimetypes
from email.message import Message
from pathlib import Path
from urllib.parse import unquote, urlsplit
from uuid import uuid4

import portalocker
from django.conf import settings

logger = logging.getLogger(__name__)


class ApiDownloadScope:
    _guard = threading.Lock()
    _last_recovery = {}

    @staticmethod
    def response_filename(url, headers):
        disposition = Message()
        disposition['Content-Disposition'] = headers.get('Content-Disposition', '')
        name = disposition.get_filename() or Path(urlsplit(url).path).name or 'response'
        name = Path(unquote(name).replace('\\', '/')).name
        if name in {'', '.', '..'}:
            name = 'response'
        if not Path(name).suffix:
            content_type = headers.get('Content-Type', '').split(';', 1)[0].strip().lower()
            name += mimetypes.guess_extension(content_type) or '.bin'
        return name

    def __init__(self):
        self.artifacts = []
        self.closed = False
        self.recover_abandoned()

    @staticmethod
    def root():
        return Path(settings.DOWNLOAD_DIR) / 'api-response'

    @classmethod
    def recover_at_startup(cls):
        try:
            removed = cls.recover_abandoned(force=True)
            if removed:
                logger.info('event=api_download_recovered count=%s', removed)
            return removed
        except (OSError, portalocker.exceptions.LockException) as error:
            logger.warning('event=api_download_recovery_incomplete exception_type=%s', type(error).__name__)
            return 0

    @classmethod
    def recover_abandoned(cls, *, force=False):
        root = cls.root()
        if root.is_symlink():
            raise OSError('download scope root cannot be a symlink')
        if not root.exists():
            return 0
        with cls._guard:
            key = (os.getpid(), str(root))
            if not force and time.monotonic() - cls._last_recovery.get(key, 0) < 60:
                return 0
            cls._last_recovery[key] = time.monotonic()
        count = 0
        with portalocker.Lock(str(root / '.registry'), timeout=5):
            for directory in root.iterdir():
                if directory.is_symlink() or not re.fullmatch(r'request-[a-f0-9]{32}', directory.name):
                    continue
                marker = directory / '.owner'
                if not directory.is_dir() or marker.is_symlink() or not marker.is_file():
                    continue
                try:
                    with portalocker.Lock(str(marker), mode='r+', timeout=0) as handle:
                        if handle.read() != directory.name:
                            continue
                        # 目录只包含该请求自己的文件；锁未取得时绝不依赖文件年龄猜测结束。
                        for child in directory.iterdir():
                            if child.name != '.owner':
                                if child.is_dir() and not child.is_symlink():
                                    raise OSError('unexpected nested download directory')
                                if not child.is_symlink():
                                    child.chmod(0o600)
                                child.unlink()
                    marker.unlink()
                    directory.rmdir()
                    count += 1
                except portalocker.exceptions.LockException:
                    continue
                except OSError as error:
                    logger.warning('event=api_download_recovery_incomplete request_id=%s exception_type=%s',
                                   directory.name, type(error).__name__)
        return count

    def save(self, chunks, name='response.bin'):
        if self.closed:
            raise OSError('download scope already closed')
        root = self.root()
        if root.is_symlink():
            raise OSError('download scope root cannot be a symlink')
        root.mkdir(parents=True, exist_ok=True, mode=0o700)
        name = Path(name).name if name else 'response.bin'
        if name in ('.', '..') or not name:
            name = 'response.bin'
        with portalocker.Lock(str(root / '.registry'), timeout=5):
            directory = root / ('request-' + uuid4().hex)
            directory.mkdir(mode=0o700)
            lock = portalocker.Lock(str(directory / '.owner'), mode='a+', timeout=0)
            try:
                handle = lock.acquire()
                handle.write(directory.name)
                handle.flush()
            except BaseException:
                lock.release()
                (directory / '.owner').unlink(missing_ok=True)
                directory.rmdir()
                raise
            self.artifacts.append((directory, lock))
        try:
            destination = directory / name
            # 不使用远端文件名作为控制文件，也不覆盖任何已有文件。
            if name in ('.owner', '.registry'):
                destination = directory / 'response.bin'
            with destination.open('xb') as output:
                for chunk in chunks:
                    if chunk:
                        output.write(chunk)
            destination.chmod(0o400)
            return str(destination)
        except BaseException:
            self._remove(directory, lock)
            self.artifacts.remove((directory, lock))
            raise

    @staticmethod
    def _remove(directory, lock):
        # 正常收尾仍持有原文件锁；先移除数据再释放锁，避免与恢复者交错。
        with portalocker.Lock(str(directory.parent / '.registry'), timeout=5):
            try:
                for child in directory.iterdir():
                    if child.name != '.owner':
                        if not child.is_symlink():
                            child.chmod(0o600)
                        child.unlink()
            finally:
                lock.release()
            (directory / '.owner').unlink()
            directory.rmdir()

    def close(self):
        errors = []
        for directory, lock in list(self.artifacts):
            try:
                self._remove(directory, lock)
                self.artifacts.remove((directory, lock))
            except OSError as error:
                errors.append(error)
        self.closed = not self.artifacts
        if errors:
            raise errors[0]
