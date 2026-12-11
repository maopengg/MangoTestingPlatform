follow_backend_logs() {
  tail -n +1 -f "$@" &
  backend_log_pid=$!
}

stop_following_backend_logs() {
  if [ -n "${backend_log_pid:-}" ]; then
    kill "$backend_log_pid" 2>/dev/null || true
    wait "$backend_log_pid" 2>/dev/null || true
  fi
}
