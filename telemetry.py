import os
import socket
import time
import platform
import psutil


class SystemTelemetry:
    def __init__(self):
        self._last_net = psutil.net_io_counters()
        self._last_disk = psutil.disk_io_counters()
        self._last_time = time.time()
        for p in psutil.process_iter(["pid"]):
            try:
                p.cpu_percent(interval=None)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass

    def _get_cpu_temp(self):
        thermal_base = "/sys/class/thermal"
        if os.path.exists(thermal_base):
            for zone in sorted(os.listdir(thermal_base)):
                if zone.startswith("thermal_zone"):
                    try:
                        with open(os.path.join(thermal_base, zone, "type")) as f:
                            z_type = f.read().strip().lower()
                        if any(k in z_type for k in ("x86_pkg_temp", "cpu", "acpitz", "soc")):
                            with open(os.path.join(thermal_base, zone, "temp")) as f:
                                return round(int(f.read().strip()) / 1000.0, 1)
                    except (OSError, ValueError):
                        continue

        if hasattr(psutil, "sensors_temperatures"):
            temps = psutil.sensors_temperatures()
            for _, entries in temps.items():
                if entries:
                    return round(entries[0].current, 1)
        return None

    def _get_battery(self):
        bat = psutil.sensors_battery()
        if not bat:
            return {"present": False, "percent": 100, "plugged": True, "secs_left": None}
        return {
            "present": True,
            "percent": round(bat.percent, 1),
            "plugged": bat.power_plugged,
            "secs_left": bat.secsleft if bat.secsleft > 0 else None,
        }

    def _get_interfaces(self):
        addrs = psutil.net_if_addrs()
        stats = psutil.net_if_stats()
        interfaces = []
        for iface, addr_list in addrs.items():
            st = stats.get(iface)
            if not st or not st.isup:
                continue
            ipv4 = next((a.address for a in addr_list if a.family == socket.AF_INET), None)
            if ipv4:
                interfaces.append({
                    "iface": iface,
                    "ipv4": ipv4,
                    "speed_mbps": st.speed,
                })
        return interfaces[:6]

    def _get_socket_summary(self):
        try:
            conns = psutil.net_connections(kind="inet")
            established = sum(1 for c in conns if c.status == psutil.CONN_ESTABLISHED)
            listening = sum(1 for c in conns if c.status == psutil.CONN_LISTEN)
            return {"total": len(conns), "established": established, "listening": listening}
        except (psutil.AccessDenied, psutil.Error):
            return {"total": 0, "established": 0, "listening": 0}

    def _get_top_processes(self, limit=5):
        procs = []
        num_cores = psutil.cpu_count() or 1
        for p in psutil.process_iter(["pid", "name", "cpu_percent", "memory_percent"]):
            try:
                info = p.info
                if info["pid"] == 0:
                    continue
                cpu_norm = round((info["cpu_percent"] or 0.0) / num_cores, 1)
                mem_pct = round(info["memory_percent"] or 0.0, 1)
                procs.append({
                    "pid": info["pid"],
                    "name": (info["name"] or "unknown")[:20],
                    "cpu": cpu_norm,
                    "mem": mem_pct,
                })
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue

        procs.sort(key=lambda x: (x["cpu"], x["mem"]), reverse=True)
        return procs[:limit]

    def snapshot(self):
        now = time.time()
        dt = max(now - self._last_time, 0.1)

        cpu_percent = psutil.cpu_percent(interval=None)
        cpu_per_core = psutil.cpu_percent(interval=None, percpu=True)
        load_1, load_5, load_15 = os.getloadavg() if hasattr(os, "getloadavg") else (0.0, 0.0, 0.0)

        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()

        disk_usage = psutil.disk_usage("/")
        disk_io = psutil.disk_io_counters()
        read_mb = round((disk_io.read_bytes - self._last_disk.read_bytes) / (1024**2) / dt, 2) if disk_io else 0.0
        write_mb = round((disk_io.write_bytes - self._last_disk.write_bytes) / (1024**2) / dt, 2) if disk_io else 0.0

        net = psutil.net_io_counters()
        rx_kbps = round((net.bytes_recv - self._last_net.bytes_recv) / 1024.0 / dt, 1)
        tx_kbps = round((net.bytes_sent - self._last_net.bytes_sent) / 1024.0 / dt, 1)

        self._last_net = net
        self._last_disk = disk_io
        self._last_time = now

        uptime_sec = int(now - psutil.boot_time())
        hours, rem = divmod(uptime_sec, 3600)
        mins, _ = divmod(rem, 60)

        return {
            "timestamp": int(now * 1000),
            "daemon_pid": os.getpid(),
            "host": {
                "node": platform.node(),
                "os": f"{platform.system()} {platform.release()}",
                "arch": platform.machine(),
                "uptime": f"{hours}h {mins}m",
                "load_avg": [round(load_1, 2), round(load_5, 2), round(load_15, 2)],
            },
            "cpu": {
                "total_percent": cpu_percent,
                "cores": cpu_per_core,
                "temp_c": self._get_cpu_temp(),
            },
            "memory": {
                "percent": mem.percent,
                "used_gb": round(mem.used / (1024**3), 2),
                "total_gb": round(mem.total / (1024**3), 2),
                "swap_percent": swap.percent,
            },
            "disk": {
                "percent": disk_usage.percent,
                "used_gb": round(disk_usage.used / (1024**3), 1),
                "total_gb": round(disk_usage.total / (1024**3), 1),
                "read_mb_s": max(0.0, read_mb),
                "write_mb_s": max(0.0, write_mb),
            },
            "battery": self._get_battery(),
            "network": {
                "rx_kbps": max(0.0, rx_kbps),
                "tx_kbps": max(0.0, tx_kbps),
                "interfaces": self._get_interfaces(),
                "sockets": self._get_socket_summary(),
            },
            "processes": self._get_top_processes(5),
        }