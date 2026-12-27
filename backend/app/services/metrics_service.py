import os
import psutil


def get_process_memory_mb(extra_pid: int | None = None) -> dict:
    """Measure actual RSS memory of Python backend + local llama-server child process."""
    backend_rss = 0.0
    llama_rss = 0.0
    try:
        proc = psutil.Process(os.getpid())
        backend_rss = proc.memory_info().rss / (1024 * 1024)
        for child in proc.children(recursive=True):
            try:
                if "llama" in child.name().lower():
                    llama_rss += child.memory_info().rss / (1024 * 1024)
                else:
                    backend_rss += child.memory_info().rss / (1024 * 1024)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
    except Exception:
        pass

    if llama_rss == 0.0 and extra_pid:
        try:
            lp = psutil.Process(extra_pid)
            llama_rss = lp.memory_info().rss / (1024 * 1024)
        except Exception:
            pass

    total_rss = backend_rss + llama_rss
    vm = psutil.virtual_memory()
    return {
        "backend_rss_mb": round(backend_rss, 1),
        "llm_server_rss_mb": round(llama_rss, 1),
        "total_app_rss_mb": round(total_rss, 1),
        "system_total_gb": round(vm.total / (1024**3), 2),
        "system_available_gb": round(vm.available / (1024**3), 2),
        "system_percent_used": round(vm.percent, 1),
    }
