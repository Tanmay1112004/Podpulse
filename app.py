import os, time, socket, platform, signal
from datetime import datetime, timezone
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)
START = time.time()
HITS = {"total": 0}
IN_K8S = bool(os.getenv("KUBERNETES_SERVICE_HOST"))
VERSION = os.getenv("APP_VERSION", "2.0.0")


def info():
    return {
        "pod_name": os.getenv("POD_NAME", socket.gethostname()),
        "pod_ip": os.getenv("POD_IP", "n/a"),
        "node_name": os.getenv("NODE_NAME", "n/a"),
        "namespace": os.getenv("POD_NAMESPACE", "n/a"),
        "app_version": VERSION,
        "environment": os.getenv("APP_ENV", "local"),
        "python": platform.python_version(),
        "in_kubernetes": IN_K8S,
        "uptime_seconds": int(time.time() - START),
        "server_time_utc": datetime.now(timezone.utc).strftime("%H:%M:%S"),
        "requests_served": HITS["total"],
    }


def read(path):
    try:
        with open(path) as f:
            return f.read().strip()
    except OSError:
        return None


def memory_mb():
    """Container memory (cgroup v2/v1), falling back to host /proc/meminfo."""
    used = read("/sys/fs/cgroup/memory.current") or read("/sys/fs/cgroup/memory/memory.usage_in_bytes")
    limit = read("/sys/fs/cgroup/memory.max") or read("/sys/fs/cgroup/memory/memory.limit_in_bytes")
    if used:
        used = int(used) / 1048576
        if limit and limit.isdigit() and int(limit) < 1 << 50:
            return round(used), round(int(limit) / 1048576)
    meminfo = read("/proc/meminfo")
    if meminfo:
        m = {l.split(":")[0]: int(l.split()[1]) for l in meminfo.splitlines()}
        total = m["MemTotal"] / 1024
        return round(total - m.get("MemAvailable", 0) / 1024), round(total)
    return None, None


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/api/info")
def api_info():
    HITS["total"] += 1
    return jsonify(info())


@app.route("/api/stats")
def api_stats():
    used, total = memory_mb()
    try:
        load = round(os.getloadavg()[0], 2)
    except (AttributeError, OSError):
        load = None
    return jsonify(memory_used_mb=used, memory_total_mb=total,
                   load_1m=load, cpus=os.cpu_count())


@app.route("/api/crash", methods=["POST"])
def crash():
    """Chaos demo: stop the container so Kubernetes restarts it. Only inside Kubernetes."""
    if not IN_K8S:
        return jsonify(error="Crash demo only works inside Kubernetes."), 400
    pid = os.getppid()  # gunicorn master
    app.logger.warning("Crash requested - stopping container")
    os.kill(pid, signal.SIGTERM)
    return jsonify(status="stopping")


@app.route("/health")
def health():
    return jsonify(status="ok", pod=info()["pod_name"]), 200


@app.route("/metrics")
def metrics():
    return (f"podpulse_requests_total {HITS['total']}\n"
            f"podpulse_uptime_seconds {int(time.time() - START)}\n"), 200, {"Content-Type": "text/plain"}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
