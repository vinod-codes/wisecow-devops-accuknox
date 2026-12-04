#!/usr/bin/env python3
"""Log File Analyzer.

Reads a log file and writes a short summary report:

  * How many lines there are in total, and how many of each level
    (INFO, WARNING, ERROR, DEBUG).
  * The most frequent error messages, with their counts.
  * Unusual activity: lines that do not look like a normal log line,
    and error messages that repeat again and again.

A normal log line looks like this:
    2026-12-04 10:15:22 ERROR Connection refused to database

Anything that does not match that shape is listed under "Unusual lines"
so a human can look at it. It only uses the Python standard library.

Usage:
    python3 log_file_analyzer.py sample.log
    python3 log_file_analyzer.py /var/log/app.log --top 5
    python3 log_file_analyzer.py sample.log --output report.txt
"""

import argparse
import re
import sys
from collections import Counter

# A normal line: date, time, level, then the message.
LOG_LINE = re.compile(
    r"^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\s+(INFO|WARNING|ERROR|DEBUG)\s+(.*)$"
)


def analyze(path, top_n=5):
    """Read the log file and return the report as a list of text lines."""
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        print("Error: no such file: %s" % path, file=sys.stderr)
        sys.exit(2)

    total = len(lines)
    by_level = Counter()
    error_messages = Counter()
    unusual = []

    for line in lines:
        match = LOG_LINE.match(line)
        if not match:
            unusual.append(line)
            continue
        _, level, message = match.groups()
        by_level[level] += 1
        if level == "ERROR":
            error_messages[message.strip()] += 1

    report = []
    report.append("Log file report -- %s" % path)
    report.append("-" * 50)
    report.append("Total lines: %d" % total)
    report.append("")
    report.append("Lines by level:")
    for level in ("INFO", "WARNING", "ERROR", "DEBUG"):
        report.append("  %-8s %d" % (level, by_level.get(level, 0)))
    report.append("")

    errors_total = by_level.get("ERROR", 0)
    report.append("Most frequent errors (top %d of %d error lines):"
                  % (top_n, errors_total))
    if error_messages:
        for message, count in error_messages.most_common(top_n):
            report.append("  %3d x  %s" % (count, message))
    else:
        report.append("  None -- no ERROR lines found.")
    report.append("")

    report.append("Unusual activity:")
    repeated = {m: c for m, c in error_messages.items() if c >= 3}
    if repeated:
        report.append("  Errors repeating 3 or more times (worth investigating):")
        for message, count in sorted(repeated.items(), key=lambda kv: -kv[1]):
            report.append("    %3d x  %s" % (count, message))
    if unusual:
        report.append("  Lines that do not match the normal log shape (%d):" % len(unusual))
        for line in unusual[:10]:
            report.append("    %s" % line)
        if len(unusual) > 10:
            report.append("    ... and %d more" % (len(unusual) - 10))
    if not repeated and not unusual:
        report.append("  None -- nothing unusual found.")
    return report


def main():
    parser = argparse.ArgumentParser(
        description="Summarize a log file: counts by level, top errors, unusual lines.")
    parser.add_argument("logfile", help="Path to the log file to analyze")
    parser.add_argument("--top", type=int, default=5,
                        help="How many of the most frequent errors to show (default 5)")
    parser.add_argument("--output", default="",
                        help="Also write the report to this file")
    args = parser.parse_args()

    report = analyze(args.logfile, args.top)
    text = "\n".join(report)
    print(text)
    if args.output:
        with open(args.output, "w") as f:
            f.write(text + "\n")
        print("\nReport saved to %s" % args.output)


if __name__ == "__main__":
    main()
