from urllib.parse import urlsplit

import httpx
from mcp.shared.exceptions import McpError

from src.apps.auto_api.exceptions import API_TARGET_CONNECTION_FAILED, MCP_API_FAILED, McpRuntimeCallError


def safe_mcp_endpoint(url: str | None) -> str:
    """路径中也可能有凭据，只保留固定协议段，不记录查询串或用户信息。"""
    try:
        parts = urlsplit(url or '')
        host = parts.hostname
        port = parts.port
    except ValueError:
        return '未知地址'
    if parts.scheme not in ('http', 'https') or not host:
        return '未知地址'
    authority = f'[{host}]' if ':' in host else host
    if port is not None:
        authority += f':{port}'
    path = '/'.join(
        segment if segment in ('', 'mcp', 'sse', 'mcp-servers') else '[redacted]'
        for segment in parts.path.split('/')
    )
    return f'{parts.scheme}://{authority}{path[:180]}'


def mcp_call_error(error: Exception, *, stage: str, server_url: str | None) -> McpRuntimeCallError:
    # Python 3.10 下 MCP SDK 使用 exceptiongroup 回移植；不要读取异常正文、请求或响应。
    pending = [error]
    seen = set()
    causes = []
    while pending and len(seen) < 32 and len(causes) < 8:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        children = getattr(current, 'exceptions', ())
        if isinstance(children, tuple) and children:
            pending.extend(reversed(children[:8]))
            continue
        item = {'exception_type': type(current).__name__}
        if isinstance(current, httpx.HTTPStatusError):
            item['http_status'] = current.response.status_code
        elif isinstance(current, McpError) and type(current.error.code) is int:
            item['rpc_code'] = current.error.code
        elif isinstance(current, OSError) and type(current.errno) is int:
            item['errno'] = current.errno
        if item not in causes:
            causes.append(item)
        if current.__cause__ is not None:
            pending.append(current.__cause__)

    details = {'stage': stage, 'target_url': safe_mcp_endpoint(server_url), 'causes': causes}
    reasons = [
        ' '.join([cause['exception_type'], *(
            f'{label} {cause[key]}' for key, label in (
                ('http_status', 'HTTP'), ('rpc_code', 'JSON-RPC'), ('errno', 'errno'),
            ) if key in cause
        )])
        for cause in causes
    ]
    summary = f"阶段={stage}，目标={details['target_url']}，原因={'；'.join(reasons) or type(error).__name__}"
    definition = API_TARGET_CONNECTION_FAILED if isinstance(error, OSError) else MCP_API_FAILED
    return McpRuntimeCallError(definition, value=(summary,), details=details)
