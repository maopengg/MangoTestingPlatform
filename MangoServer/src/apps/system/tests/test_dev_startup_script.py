import os
from pathlib import Path
import shutil
import signal
import subprocess
import tempfile
import time
import unittest


class DevStartupScriptTests(unittest.TestCase):
    script = Path(__file__).resolve().parents[4] / "scripts" / "start_dev_services.sh"

    def start_commands(self, environment):
        with tempfile.TemporaryDirectory(prefix="mango-startup-test-") as directory:
            root = Path(directory)
            executable = root / "python-stub"
            command_log = root / "commands.log"
            executable.write_text(
                '#!/usr/bin/env bash\nprintf "%s\\n" "$*" >> "$MANGO_TEST_COMMAND_LOG"\n',
                encoding="utf-8",
            )
            executable.chmod(0o700)
            result = subprocess.run(
                ["bash", str(self.script)],
                env={
                    **os.environ,
                    "ENV_NAME": environment,
                    "PYTHON_BIN": str(executable),
                    "LOG_DIR": str(root / "logs"),
                    "MANGO_TEST_COMMAND_LOG": str(command_log),
                    "API_WORKER_COUNT": "0",
                    "START_MCP": "0",
                },
                capture_output=True,
                text=True,
                timeout=10,
                check=True,
            )
            return command_log.read_text(encoding="utf-8"), result.stdout

    def test_dev_starts_cleanup_only_scheduler_and_keeps_manual_api_server(self):
        for environment in ("dev", "dev1"):
            with self.subTest(environment=environment):
                commands, output = self.start_commands(environment)
                scheduler = next(line for line in commands.splitlines() if 'run_scheduler' in line)
                self.assertIn('--cleanup-only', scheduler)
                self.assertIn("-m uvicorn src.asgi:development_application --factory", commands)
                self.assertIn("--reload --reload-dir", commands)
                self.assertIn("init_system_data", commands)
                self.assertIn("仅执行清理", output)

    def test_other_environments_keep_scheduler(self):
        for environment in ("test", "master"):
            with self.subTest(environment=environment):
                commands, _ = self.start_commands(environment)
                self.assertIn(f"run_scheduler --env={environment}", commands)
                self.assertNotIn('--cleanup-only', commands)

    def test_local_launchers_stream_backend_logs_and_stop_on_interrupt(self):
        repo = self.script.parents[2]
        launchers = {
            "scripts/启动-全部服务.sh": (
                "core-api", "realtime-service", "mcp-service", "monitoring-service", "api-worker",
            ),
            "scripts/启动-后端+前端+WebSocket服务.sh": ("core-api", "realtime-service"),
            "MangoServer/scripts/start_dev_services.sh": (
                "core-api", "realtime-service", "scheduler-service", "monitoring-service", "api-worker",
            ),
            "scripts/启动-MCP服务.sh": ("mcp-service",),
        }
        for launcher, services in launchers.items():
            with self.subTest(launcher=launcher), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                for folder in ("scripts", "MangoServer/scripts", "MangoServer/src", "mango-console", "bin"):
                    (root / folder).mkdir(parents=True)
                shutil.copyfile(repo / launcher, root / launcher)
                shutil.copyfile(repo / "scripts/local_dev_logs.sh", root / "scripts/local_dev_logs.sh")
                (root / "scripts/local_dev_ports.sh").write_text("cleanup_port() { :; }\n")
                (root / "scripts/local_dev_dependencies.sh").write_text(
                    "ensure_python_environment() { :; }\nensure_frontend_dependencies() { :; }\n"
                )
                (root / "MangoServer/manage.py").touch()
                python = root / "bin/python-stub"
                python.write_text(
                    '#!/bin/sh\n'
                    'case "$1:$2" in -c:*|manage.py:init_system_data) exit 0;; esac\n'
                    'echo "backend marker: $MANGO_SERVICE_NAME (unbuffered=$PYTHONUNBUFFERED)"\n'
                    'exec sleep 30\n'
                )
                npm = root / "bin/npm"
                npm.write_text('#!/bin/sh\necho "frontend marker"\nexec sleep 30\n')
                python.chmod(0o700)
                npm.chmod(0o700)
                log_dir = root / "service logs"
                terminal_log = root / "terminal.log"
                shell = "bash" if launcher.startswith("MangoServer/") else "sh"
                starts_frontend = launcher.endswith(("全部服务.sh", "+WebSocket服务.sh"))
                frontend_log = log_dir / "web.log"
                with terminal_log.open("w") as output, subprocess.Popen(
                    [shell, str(root / launcher)],
                    env={**os.environ, "ENV_NAME": "dev", "API_WORKER_COUNT": "1", "START_MCP": "0",
                         "PYTHON_BIN": str(python), "LOG_DIR": str(log_dir),
                         "PATH": f"{root / 'bin'}{os.pathsep}{os.environ['PATH']}"},
                    stdin=subprocess.PIPE, stdout=output, stderr=subprocess.STDOUT, start_new_session=True,
                ) as process:
                    try:
                        if launcher.endswith("全部服务.sh"):
                            process.stdin.write("确认启动全部服务\n".encode())
                        process.stdin.close()
                        markers = [f"backend marker: {name} (unbuffered=1)" for name in services]
                        deadline = time.monotonic() + 8
                        while time.monotonic() < deadline and process.poll() is None:
                            terminal = terminal_log.read_text()
                            frontend_ready = not starts_frontend or (
                                frontend_log.exists() and "frontend marker" in frontend_log.read_text()
                            )
                            if frontend_ready and all(marker in terminal for marker in markers):
                                break
                            time.sleep(0.05)
                        terminal = terminal_log.read_text()
                        for marker in markers:
                            self.assertIn(marker, terminal)
                        self.assertNotIn("frontend marker", terminal)
                        if "core-api" in services:
                            self.assertIn(markers[0], (log_dir / "core-api.log").read_text())
                        if starts_frontend:
                            self.assertIn("frontend marker", frontend_log.read_text())
                        process.send_signal(signal.SIGINT)
                        expected = -signal.SIGINT if launcher.endswith("启动-MCP服务.sh") else 130
                        self.assertEqual(process.wait(timeout=8), expected)
                        with self.assertRaises(ProcessLookupError):
                            os.killpg(process.pid, 0)
                    finally:
                        try:
                            os.killpg(process.pid, signal.SIGKILL)
                        except ProcessLookupError:
                            pass

    def test_missing_dependencies_stop_before_initialization_and_service_start(self):
        with tempfile.TemporaryDirectory(prefix='mango-startup-dependency-') as directory:
            root = Path(directory)
            executable = root / 'python-stub'
            executable.write_text('#!/bin/sh\nexit 1\n')
            executable.chmod(0o700)
            result = subprocess.run(['bash', str(self.script)], env={**os.environ,
                'PYTHON_BIN': str(executable), 'LOG_DIR': str(root / 'logs')},
                capture_output=True, text=True, timeout=10)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('后端依赖不完整', result.stderr)
            self.assertNotIn('Initializing system data', result.stdout)
