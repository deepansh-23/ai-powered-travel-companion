"""In-memory API Monitoring and Diagnostics for Admin Dashboard.

Collects real request metrics and sanitized diagnostics events using FastAPI middleware.
- Bounded memory storage (deque of up to 10,000 requests, up to 300 diagnostics events).
- Safe: never logs request bodies, passwords, cookies, authorization headers, or secrets.
- Redacts query parameters to prevent leaking tokens or user identifiers.
- Excludes static files, health check endpoints, and admin monitoring/settings calls to avoid recursion.
- Instrumentation failures never break normal application requests.
"""

import logging
import os
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger(__name__)

# Excluded path prefixes and exact paths
EXCLUDED_PREFIXES = (
    "/admin",
    "/css",
    "/js",
    "/images",
    "/fonts",
    "/favicon.ico",
    "/static",
)

EXCLUDED_EXACT = {
    "/api/health",
    "/api/admin/monitoring",
    "/api/admin/system-health",
    "/api/admin/diagnostics",
    "/api/admin/settings",
    "/api/settings/public",
    "/docs",
    "/redoc",
    "/openapi.json",
}


def _mask_ip(ip: Optional[str]) -> str:
    if not ip or ip == "unknown":
        return "unknown"
    if ":" in ip:  # IPv6
        parts = ip.split(":")
        return f"{parts[0]}:{parts[1]}::xxxx" if len(parts) >= 2 else "ipv6:xxxx"
    parts = ip.split(".")
    if len(parts) == 4:
        return f"{parts[0]}.{parts[1]}.{parts[2]}.xxx"
    return "xxx.xxx.xxx.xxx"


def _sanitize_error_summary(status_code: int, path: str, exc_type: Optional[str] = None) -> str:
    summaries = {
        400: "Bad Request: Invalid or missing parameters",
        401: "Unauthorized: Authentication or step-up required",
        403: "Forbidden: Permission denied or human verification required",
        404: "Not Found: Resource or route does not exist",
        409: "Conflict: Resource state conflict",
        422: "Unprocessable Entity: Schema validation failed",
        429: "Too Many Requests: Rate limit exceeded",
        500: "Internal Server Error: Application exception handled safely",
        502: "Bad Gateway: Downstream service unavailable",
        503: "Service Unavailable: Maintenance or temporary outage",
        504: "Gateway Timeout: Upstream response timed out",
    }
    base = summaries.get(status_code, f"HTTP {status_code}: Request completed with failure status")
    if exc_type and status_code >= 500:
        base += f" ({exc_type})"
    return base


class RequestRecord:
    __slots__ = ("timestamp", "method", "path", "status_code", "duration_ms")

    def __init__(self, timestamp: float, method: str, path: str, status_code: int, duration_ms: float):
        self.timestamp = timestamp
        self.method = method
        self.path = path
        self.status_code = status_code
        self.duration_ms = duration_ms


class DiagnosticRecord:
    __slots__ = ("id", "timestamp", "method", "endpoint", "status_code", "error_summary", "duration_ms", "client_ip_masked")

    def __init__(self, id: str, timestamp: str, method: str, endpoint: str, status_code: int, error_summary: str, duration_ms: float, client_ip_masked: str):
        self.id = id
        self.timestamp = timestamp
        self.method = method
        self.endpoint = endpoint
        self.status_code = status_code
        self.error_summary = error_summary
        self.duration_ms = duration_ms
        self.client_ip_masked = client_ip_masked

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "timestamp": self.timestamp,
            "method": self.method,
            "endpoint": self.endpoint,
            "status_code": self.status_code,
            "error_summary": self.error_summary,
            "duration_ms": round(self.duration_ms, 2),
            "client_ip_masked": self.client_ip_masked,
        }


class ApiMetricsTracker:
    def __init__(self, max_records: int = 10000, max_diagnostics: int = 300):
        self.records: deque = deque(maxlen=max_records)
        self.diagnostics: deque = deque(maxlen=max_diagnostics)
        self.start_time: float = time.time()
        self.start_datetime_iso: str = datetime.now(timezone.utc).isoformat()
        self.total_requests_recorded: int = 0

    def record(self, method: str, path: str, status_code: int, duration_ms: float, client_ip: Optional[str] = None, exc_type: Optional[str] = None) -> None:
        try:
            now = time.time()
            self.records.append(RequestRecord(now, method, path, status_code, duration_ms))
            self.total_requests_recorded += 1

            # If request resulted in an error (4xx or 5xx), record a sanitized diagnostic event
            if status_code >= 400:
                diag_id = f"diag_{int(now * 1000)}_{secrets.token_hex(3)}"
                timestamp_iso = datetime.fromtimestamp(now, tz=timezone.utc).isoformat()
                summary = _sanitize_error_summary(status_code, path, exc_type)
                masked_ip = _mask_ip(client_ip)

                self.diagnostics.append(
                    DiagnosticRecord(
                        id=diag_id,
                        timestamp=timestamp_iso,
                        method=method,
                        endpoint=path,
                        status_code=status_code,
                        error_summary=summary,
                        duration_ms=duration_ms,
                        client_ip_masked=masked_ip,
                    )
                )
        except Exception:
            pass

    def get_metrics(self, window_minutes: int = 15) -> Dict[str, Any]:
        """Aggregate metrics for the requested time window (e.g. 15 or 1440)."""
        now = time.time()
        cutoff = now - (window_minutes * 60)

        # Snapshot records safely
        recent = [r for r in list(self.records) if r.timestamp >= cutoff]

        total = len(recent)
        successful = 0
        failed = 0
        c4xx = 0
        c5xx = 0
        total_duration = 0.0

        endpoints_latency = defaultdict(list)
        endpoints_errors = defaultdict(int)
        endpoints_last_error = {}
        recent_failures: List[Dict[str, Any]] = []

        for r in recent:
            total_duration += r.duration_ms
            endpoint_key = f"{r.method} {r.path}"
            endpoints_latency[endpoint_key].append(r.duration_ms)

            if 200 <= r.status_code < 400:
                successful += 1
            else:
                failed += 1
                if 400 <= r.status_code < 500:
                    c4xx += 1
                elif r.status_code >= 500:
                    c5xx += 1
                endpoints_errors[endpoint_key] += 1
                endpoints_last_error[endpoint_key] = r.status_code

                # Collect recent failures
                recent_failures.append({
                    "timestamp": datetime.fromtimestamp(r.timestamp, tz=timezone.utc).isoformat(),
                    "method": r.method,
                    "path": r.path,
                    "status_code": r.status_code,
                    "duration_ms": round(r.duration_ms, 2),
                })

        avg_response_time = round(total_duration / total, 2) if total > 0 else 0.0
        error_rate = round((failed / total) * 100, 2) if total > 0 else 0.0

        # Slowest endpoints
        slowest_list = []
        for ep, durations in endpoints_latency.items():
            if durations:
                ep_avg = sum(durations) / len(durations)
                ep_max = max(durations)
                slowest_list.append({
                    "endpoint": ep,
                    "avg_duration_ms": round(ep_avg, 2),
                    "max_duration_ms": round(ep_max, 2),
                    "count": len(durations),
                })
        slowest_list.sort(key=lambda x: x["avg_duration_ms"], reverse=True)
        slowest_endpoints = slowest_list[:10]

        # Endpoints with most errors
        error_list = []
        for ep, err_count in endpoints_errors.items():
            error_list.append({
                "endpoint": ep,
                "error_count": err_count,
                "last_status_code": endpoints_last_error.get(ep, 500),
            })
        error_list.sort(key=lambda x: x["error_count"], reverse=True)
        most_errors = error_list[:10]

        # Reverse recent failures to show newest first, limit to 30
        recent_failures.reverse()
        recent_failures = recent_failures[:30]

        return {
            "window_minutes": window_minutes,
            "window_label": "Last 15 Minutes" if window_minutes <= 15 else "Last 24 Hours",
            "total_requests": total,
            "successful_requests": successful,
            "failed_requests": failed,
            "c4xx_count": c4xx,
            "c5xx_count": c5xx,
            "error_rate_percent": error_rate,
            "avg_response_time_ms": avg_response_time,
            "slowest_endpoints": slowest_endpoints,
            "endpoints_with_most_errors": most_errors,
            "recent_failures": recent_failures,
            "process_started_at": self.start_datetime_iso,
            "uptime_seconds": int(now - self.start_time),
            "total_lifetime_requests": self.total_requests_recorded,
            "is_in_memory": True,
        }

    def get_diagnostics(
        self,
        level: str = "all",
        search: Optional[str] = None,
        limit: int = 50,
    ) -> Dict[str, Any]:
        """Return real, sanitized diagnostic error events."""
        events = list(self.diagnostics)
        events.reverse()  # Newest first

        filtered = []
        c4xx = 0
        c5xx = 0

        search_term = (search or "").strip().lower()

        for ev in events:
            if 400 <= ev.status_code < 500:
                c4xx += 1
            elif ev.status_code >= 500:
                c5xx += 1

            if level == "4xx" and not (400 <= ev.status_code < 500):
                continue
            if level == "5xx" and not (ev.status_code >= 500):
                continue

            if search_term:
                match = (
                    search_term in ev.endpoint.lower()
                    or search_term in ev.method.lower()
                    or search_term in str(ev.status_code)
                    or search_term in ev.error_summary.lower()
                )
                if not match:
                    continue

            filtered.append(ev.to_dict())

        return {
            "items": filtered[:limit],
            "total_recorded": len(self.diagnostics),
            "c4xx_count": c4xx,
            "c5xx_count": c5xx,
            "app_uptime_seconds": int(time.time() - self.start_time),
            "server_time": datetime.now(timezone.utc).isoformat(),
        }


# Global instance
metrics_tracker = ApiMetricsTracker()


# ──────────────────── App Process vs. Host Machine Memory ───────────────────

_MB = 1024 * 1024
_GB = 1024 * _MB

APP_RSS_WARN_MB = 1024.0
APP_RSS_CRIT_MB = 2048.0
APP_PCT_WARN = 50.0
APP_PCT_CRIT = 75.0
HOST_PCT_WARN = 85.0
APP_SMALL_MB = 512.0


def _read_text(path: str) -> Optional[str]:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return fh.read()
    except Exception:
        return None


def _proc_kv_bytes(blob: Optional[str], key: str) -> Optional[int]:
    if not blob:
        return None
    for line in blob.splitlines():
        if line.startswith(key + ":"):
            try:
                return int(line.split()[1]) * 1024
            except (IndexError, ValueError):
                return None
    return None


def _cgroup_limits() -> Tuple[Optional[int], Optional[int]]:
    """Return (limit_bytes, working_set_bytes) if running inside a memory-limited container."""
    limit = used = None
    v2_max = _read_text("/sys/fs/cgroup/memory.max")
    if v2_max is not None:
        v2_max = v2_max.strip()
        if v2_max.isdigit():
            limit = int(v2_max)
        cur = _read_text("/sys/fs/cgroup/memory.current")
        if cur and cur.strip().isdigit():
            used = int(cur.strip())
            stat = _read_text("/sys/fs/cgroup/memory.stat") or ""
            for line in stat.splitlines():
                if line.startswith("inactive_file "):
                    used = max(0, used - int(line.split()[1]))
                    break
    else:
        v1_lim = _read_text("/sys/fs/cgroup/memory/memory.limit_in_bytes")
        if v1_lim and v1_lim.strip().isdigit() and int(v1_lim.strip()) < (1 << 60):
            limit = int(v1_lim.strip())
        v1_use = _read_text("/sys/fs/cgroup/memory/memory.usage_in_bytes")
        if v1_use and v1_use.strip().isdigit():
            used = int(v1_use.strip())
    return limit, used


def collect_memory_metrics() -> Dict[str, Any]:
    """Collect separate readings for the Python app process (RSS) and the host machine.

    Uses `vm.total - vm.available` for host used memory so reclaimable OS disk cache/buffers
    are not falsely counted as consumed memory. Falls back gracefully if psutil is absent.
    """
    host_total: Optional[int] = None
    host_available: Optional[int] = None
    host_percent: Optional[float] = None
    app_rss: Optional[int] = None
    app_peak: Optional[int] = None
    app_with_children: Optional[int] = None

    # Try psutil first (works accurately on Windows, macOS, and Linux)
    try:
        import psutil  # type: ignore

        vm = psutil.virtual_memory()
        host_total = int(vm.total)
        host_available = int(vm.available)
        host_percent = round(float(vm.percent), 1)

        proc = psutil.Process(os.getpid())
        app_rss = int(proc.memory_info().rss)

        # Include child worker processes if present (e.g., uvicorn reloader / workers)
        try:
            children = proc.children(recursive=True)
            if children:
                child_rss = 0
                for child in children:
                    try:
                        child_rss += int(child.memory_info().rss)
                    except Exception:
                        pass
                app_with_children = app_rss + child_rss
        except Exception:
            pass
    except Exception:
        pass

    # Linux /proc fallback when psutil is unavailable (or to pick up VmHWM peak)
    status_blob = _read_text("/proc/self/status")
    if app_peak is None:
        app_peak = _proc_kv_bytes(status_blob, "VmHWM")
    if app_rss is None:
        app_rss = _proc_kv_bytes(status_blob, "VmRSS")
    if host_total is None or host_available is None:
        meminfo = _read_text("/proc/meminfo")
        if host_total is None:
            host_total = _proc_kv_bytes(meminfo, "MemTotal")
        if host_available is None:
            host_available = _proc_kv_bytes(meminfo, "MemAvailable")

    host_used = max(0, host_total - host_available) if (host_total is not None and host_available is not None) else None
    if host_percent is None and host_total and host_used is not None:
        host_percent = round(host_used / host_total * 100.0, 1)

    cg_limit, cg_used = _cgroup_limits()
    in_container = bool(cg_limit and (host_total is None or cg_limit < host_total))
    effective_limit = cg_limit if in_container else host_total
    effective_used = cg_used if in_container else host_used
    effective_free = max(0, effective_limit - effective_used) if (effective_limit is not None and effective_used is not None) else None
    effective_pct = round(effective_used / effective_limit * 100.0, 1) if (effective_limit and effective_used is not None) else host_percent
    source = "container limit" if in_container else "host machine memory"

    app_rss_mb = round(app_rss / _MB, 1) if app_rss is not None else None
    app_rss_gb = round(app_rss / _GB, 3) if app_rss is not None else None
    app_pct = round((app_rss / host_total) * 100.0, 1) if (app_rss is not None and host_total) else None
    app_children_mb = round(app_with_children / _MB, 1) if app_with_children is not None else None

    app_memory = {
        "rss_bytes": app_rss,
        "rss_mb": app_rss_mb,
        "rss_gb": app_rss_gb,
        "peak_bytes": app_peak,
        "peak_mb": round(app_peak / _MB, 1) if app_peak is not None else None,
        "total_with_children_mb": app_children_mb,
        "percent_of_host": app_pct,
    }
    host_memory = {
        "total_bytes": host_total,
        "available_bytes": host_available,
        "used_bytes": host_used,
        "total_mb": round(host_total / _MB, 1) if host_total is not None else None,
        "available_mb": round(host_available / _MB, 1) if host_available is not None else None,
        "used_mb": round(host_used / _MB, 1) if host_used is not None else None,
        "total_gb": round(host_total / _GB, 2) if host_total is not None else None,
        "available_gb": round(host_available / _GB, 2) if host_available is not None else None,
        "used_gb": round(host_used / _GB, 2) if host_used is not None else None,
        "percent": host_percent,
        "source": source,
        "in_container": in_container,
    }
    return {
        "app_memory": app_memory,
        "host_memory": host_memory,
        "process_rss": app_rss,
        "process_peak": app_peak,
        "memory_limit": effective_limit,
        "memory_used": effective_used,
        "memory_free": effective_free,
        "memory_pct": effective_pct,
        "memory_source": source,
    }


def evaluate_memory_alert(mem: Dict[str, Any]) -> Optional[Dict[str, str]]:
    """Build a context-aware memory alert distinguishing app process RAM from host machine RAM."""
    app_m = mem.get("app_memory") or {}
    host_m = mem.get("host_memory") or {}
    rss_mb = app_m.get("rss_mb")
    app_pct = app_m.get("percent_of_host")
    host_used_gb = host_m.get("used_gb")
    host_total_gb = host_m.get("total_gb")
    host_pct = host_m.get("percent")
    in_container = bool(host_m.get("in_container"))

    # Inside a container (e.g. Render / Docker), container memory limit directly governs OOM risk
    if in_container and mem.get("memory_pct") is not None and mem.get("memory_limit"):
        pct = float(mem["memory_pct"])
        used_mb = round((mem.get("memory_used") or 0) / _MB, 1)
        limit_mb = round((mem.get("memory_limit") or 0) / _MB, 1)
        if pct >= 95:
            return {
                "level": "critical",
                "title": "Container memory: limit reached",
                "detail": f"Container is using {used_mb:.0f} MB of {limit_mb:.0f} MB ({pct:.0f}%). The server may restart unless memory is freed or the plan is upgraded.",
            }
        if pct >= 80:
            return {
                "level": "warning",
                "title": "Container memory: close to the limit",
                "detail": f"Container is using {used_mb:.0f} MB of {limit_mb:.0f} MB ({pct:.0f}%). Website app process is using ~{rss_mb:.0f} MB." if rss_mb is not None else f"Container is using {used_mb:.0f} MB of {limit_mb:.0f} MB ({pct:.0f}%).",
            }
        return None

    # 1. Check whether the Python website app process itself is heavy
    if rss_mb is not None and (rss_mb >= APP_RSS_CRIT_MB or (app_pct is not None and app_pct >= APP_PCT_CRIT)):
        return {
            "level": "critical",
            "title": "Website app memory: high usage",
            "detail": f"Website app process is using {rss_mb:.0f} MB ({app_pct:.1f}% of host RAM). Investigate cached data or restart the worker.",
        }
    if rss_mb is not None and (rss_mb >= APP_RSS_WARN_MB or (app_pct is not None and app_pct >= APP_PCT_WARN)):
        return {
            "level": "warning",
            "title": "Website app memory: elevated usage",
            "detail": f"Website app process is using {rss_mb:.0f} MB ({app_pct:.1f}% of host RAM).",
        }

    # 2. Host machine memory is high, but the website app itself is light
    if host_pct is not None and host_pct >= HOST_PCT_WARN and host_used_gb is not None and host_total_gb is not None:
        if rss_mb is not None and rss_mb < APP_SMALL_MB:
            return {
                "level": "info",
                "title": "Host machine memory is high (other apps)",
                "detail": (
                    f"Host machine memory is high ({host_used_gb:.1f} GB / {host_total_gb:.1f} GB used, {host_pct:.0f}%), "
                    f"mostly from other apps on this machine. Website app is only using ~{rss_mb:.0f} MB."
                ),
            }
        app_note = f" Website app process is using ~{rss_mb:.0f} MB." if rss_mb is not None else ""
        return {
            "level": "warning",
            "title": "Host machine memory is high",
            "detail": f"Host machine memory is at {host_used_gb:.1f} GB / {host_total_gb:.1f} GB ({host_pct:.0f}%).{app_note}",
        }

    return None


class ApiMetricsMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        path = request.url.path

        # Fast path check for excluded routes
        if path in EXCLUDED_EXACT or any(path.startswith(prefix) for prefix in EXCLUDED_PREFIXES):
            return await call_next(request)

        # Only track /api routes
        if not path.startswith("/api"):
            return await call_next(request)

        start_time = time.perf_counter()
        status_code = 500
        exc_type = None
        try:
            response = await call_next(request)
            status_code = response.status_code
            return response
        except Exception as exc:
            status_code = 500
            exc_type = type(exc).__name__  # class name only: no message, no traceback
            raise
        finally:
            try:
                duration_ms = (time.perf_counter() - start_time) * 1000.0
                client_ip = request.client.host if request.client else "unknown"
                # Redact query parameters — record path only
                metrics_tracker.record(
                    method=request.method,
                    path=path,
                    status_code=status_code,
                    duration_ms=duration_ms,
                    client_ip=client_ip,
                    exc_type=exc_type,
                )
            except Exception:
                # Instrumentation failure must never break application request
                pass
