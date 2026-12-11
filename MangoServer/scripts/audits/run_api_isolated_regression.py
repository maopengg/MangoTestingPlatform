"""Run API regressions without creating, migrating or connecting a business test database."""
import argparse
import importlib
import io
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


def flatten(suite):
    for entry in suite:
        if isinstance(entry, unittest.TestSuite):
            yield from flatten(entry)
        else:
            yield entry


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('modules', nargs='*', default=['src.apps.auto_api.tests'])
    parser.add_argument('--env', default='dev')
    args = parser.parse_args()
    server = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(server))
    os.environ['DJANGO_ENV'] = args.env
    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'src.settings')
    import django
    django.setup()
    from django.test import SimpleTestCase, TransactionTestCase
    selected, excluded = [], []
    loader = unittest.TestLoader()
    for name in args.modules:
        module = importlib.import_module(name)
        suite = (loader.discover(str(Path(module.__file__).parent), top_level_dir=str(server))
                 if hasattr(module, '__path__') else loader.loadTestsFromModule(module))
        for test in flatten(suite):
            if isinstance(test, SimpleTestCase) and not isinstance(test, TransactionTestCase) and not test.databases:
                selected.append(test)
            elif isinstance(test, unittest.loader._FailedTest):
                selected.append(test)
            else:
                excluded.append(test.id())
    print(f'Isolated tests: {len(selected)}; database-dependent tests not run: {len(excluded)}', flush=True)
    # Environment labels are configuration, not a dependency of offline execution semantics.
    with patch('src.apps.system.services.configuration.system_config.SystemConfigService.get_environment_display_names',
               return_value={}):
        result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(unittest.TestSuite(selected))
    print(f'RESULT run={result.testsRun} failures={len(result.failures)} errors={len(result.errors)} skipped={len(result.skipped)}')
    for test, failure in result.failures + result.errors:
        print(f'ISSUE {test.id()}\n{failure}')
    return int(not result.wasSuccessful())


if __name__ == '__main__':
    raise SystemExit(main())
