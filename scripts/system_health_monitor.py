#!/usr/bin/env python3
"""System Health Monitor.

Checks the health of a Linux computer and warns when something goes over
its limit. It checks four things:

  1. CPU usage -- how busy the processor is.
  2. Memory usage -- how much RAM is used.
  3. Disk space -- how full the main disk is.
  4. Running processes -- which programs use the most CPU.

If a number goes over its limit, the script prints an ALERT on the screen
and writes it to a log file too. It only uses the Python standard library,
so it runs with no extra install.

Usage:
    python3 system_health_monitor.py
    python3 system_health_monitor.py --cpu-threshold 80 --memory-threshold 80 --disk-threshold 85
    python3 system_health_monitor.py --log-file health.log --top 5

Exit code: 0 when everything is inside its limits, 1 when any ALERT fired,
so you can use it in a cron job or a pipeline and know something is wrong.
"""

import argparse
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime

# Default limits. A value over its limit means "something needs attention".
DEFAULT_CPU_THRESHOLD = 80.0      # percent
DEFAULT_MEMORY_THRESHOLD = 80.0   # percent
DEFAULT_DISK_THRESHOLD = 85.0     # percent


def read_cpu_times():
    """Read the total CPU time counters from /proc/stat.

    Returns a list of numbers: user, nice, system, idle, and the rest.
    """
    with open("/proc/stat") as f:
        for line in f:
            if line.startswith("cpu "):
                return [int(v) for v in line.split()[1:]]
    raise RuntimeError("Could not read CPU times from /proc/stat")


def cpu_percent(interval=0.5):
    """CPU usage in percent, measured over a short interval.

    We read the counters twice and see how much of the time between the
    two reads was idle. The rest was busy.
    """
    first = read_cpu_times()
    time.sleep(interval)
    second = read_cpu_times()
    total_diff = sum(second) - sum(first)
    idle_diff = second[3] - first[3]  # the "idle" counter is the 4th number
    if total_diff == 0:
        return 0.0
    return round((1 - idle_diff / total_diff) * 100, 1)


def memory_percent():
    """Memory usage in percent, from /proc/meminfo.

    Used memory = total memory minus memory that is free to use.
    Returns (percent used, total GB, used GB).
    """
    info = {}
    with open("/proc/meminfo") as f:
        for line in f:
            key, value = line.split(":", 1)
            info[key.strip()] = int(value.split()[0])  # value is in kB
    total_kb = info["MemTotal"]
    free_kb = info["MemAvailable"]
    used_kb = total_kb - free_kb
    percent = round(used_kb / total_kb * 100, 1)
    return percent, round(total_kb / 1024 / 1024, 2), round(used_kb / 1024 / 1024, 2)


def disk_percent(path="/"):
    """Disk usage in percent for the given path.

    Returns (percent used, total GB, used GB).
    """
    usage = shutil.disk_usage(path)
    percent = round(usage.used / usage.total * 100, 1)
    return percent, round(usage.total / 1024**3, 2), round(usage.used / 1024**3, 2)


def top_processes(n=5):
    """The n programs using the most CPU right now.

    Returns a list of (pid, name, cpu percent, memory percent).
    Falls back to just counting processes if the `ps` command is missing.
    """
    try:
        out = subprocess.run(
            ["ps", "-eo", "pid,comm,%cpu,%mem", "--sort=-%cpu"],
            capture_output=True, text=True, check=True, timeout=10,
        )
    except (FileNotFoundError, subprocess.SubprocessError):
        count = len([d for d in os.listdir("/proc") if d.isdigit()])
        return [("?", "ps not available; %d processes running" % count, 0.0, 0.0)]
    rows = []
    for line in out.stdout.strip().splitlines()[1:n + 1]:
        parts = line.split(None, 3)
        if len(parts) == 4:
            rows.append((parts[0], parts[1], float(parts[2]), float(parts[3])))
    return rows


def check(thresholds, log_file):
    """Run all four checks, print the report, and return True if any ALERT fired."""
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    alerts = []
    lines = []
    lines.append("System health check -- %s" % now)
    lines.append("-" * 50)

    cpu = cpu_percent()
    lines.append("CPU usage:    %5.1f%%  (limit %d%%)" % (cpu, thresholds["cpu"]))
    if cpu > thresholds["cpu"]:
        alerts.append("CPU usage %.1f%% is over the %d%% limit" % (cpu, thresholds["cpu"]))

    mem, mem_total, mem_used = memory_percent()
    lines.append("Memory usage: %5.1f%%  (limit %d%%)  %s GB used of %s GB"
                 % (mem, thresholds["memory"], mem_used, mem_total))
    if mem > thresholds["memory"]:
        alerts.append("Memory usage %.1f%% is over the %d%% limit" % (mem, thresholds["memory"]))

    disk, disk_total, disk_used = disk_percent("/")
    lines.append("Disk usage:   %5.1f%%  (limit %d%%)  %s GB used of %s GB"
                 % (disk, thresholds["disk"], disk_used, disk_total))
    if disk > thresholds["disk"]:
        alerts.append("Disk usage %.1f%% is over the %d%% limit" % (disk, thresholds["disk"]))

    lines.append("")
    lines.append("Top processes by CPU:")
    for pid, name, pcpu, pmem in top_processes():
        lines.append("  PID %-8s %-22s CPU %5.1f%%  MEM %5.1f%%" % (pid, name, pcpu, pmem))

    lines.append("")
    if alerts:
        lines.append("ALERTS (%d):" % len(alerts))
        for a in alerts:
            lines.append("  [ALERT] %s" % a)
    else:
        lines.append("OK: everything is inside its limits.")

    report = "\n".join(lines)
    print(report)
    if log_file:
        with open(log_file, "a") as f:
            f.write(report + "\n\n")
    return len(alerts) > 0


def main():
    parser = argparse.ArgumentParser(
        description="Check CPU, memory, disk and top processes; alert over limits.")
    parser.add_argument("--cpu-threshold", type=float, default=DEFAULT_CPU_THRESHOLD,
                        help="Alert when CPU usage is over this percent (default 80)")
    parser.add_argument("--memory-threshold", type=float, default=DEFAULT_MEMORY_THRESHOLD,
                        help="Alert when memory usage is over this percent (default 80)")
    parser.add_argument("--disk-threshold", type=float, default=DEFAULT_DISK_THRESHOLD,
                        help="Alert when disk usage is over this percent (default 85)")
    parser.add_argument("--log-file", default="",
                        help="Also write the report to this file (created if missing)")
    parser.add_argument("--top", type=int, default=5,
                        help="How many top processes to show (default 5)")
    args = parser.parse_args()

    thresholds = {"cpu": args.cpu_threshold,
                  "memory": args.memory_threshold,
                  "disk": args.disk_threshold}
    had_alert = check(thresholds, args.log_file or None)
    sys.exit(1 if had_alert else 0)


if __name__ == "__main__":
    main()
