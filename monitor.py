"""Single-device telemetry replay. No sockets, wall clock or external services."""

import math
import sqlite3
from dataclasses import dataclass


@dataclass(frozen=True)
class Frame:
    fps: float
    alarm: bool = False


def finite(value):
    return type(value) in (float, int) and math.isfinite(value)


class Monitor:
    """Single writer. Poll times are increasing seconds in the same run."""

    def __init__(self, db):
        self.db = db
        self.last = self.first_miss = self.slow_since = self.current = None
        self.misses = 0
        self.seen = False
        db.executescript("""
            CREATE TABLE IF NOT EXISTS incidents (
                id INTEGER PRIMARY KEY, kind TEXT, start REAL, confirmed REAL,
                stop REAL, reason TEXT);
            CREATE UNIQUE INDEX IF NOT EXISTS one_open ON incidents(kind)
                WHERE reason IS NULL;
            CREATE TABLE IF NOT EXISTS samples (
                seq INTEGER PRIMARY KEY, gauge TEXT, value REAL, state TEXT);
            CREATE INDEX IF NOT EXISTS by_gauge ON samples(gauge, seq);
        """)
        # After restart the end of an incident is unknown. Preserve that fact.
        with db:
            db.execute("UPDATE incidents SET reason='restart' WHERE reason IS NULL")

    def _open(self, kind, start, now):
        self.db.execute(
            "INSERT OR IGNORE INTO incidents(kind, start, confirmed) VALUES (?,?,?)",
            (kind, start, now),
        )

    def _close(self, kind, now, reason="recovered"):
        self.db.execute(
            "UPDATE incidents SET stop=?, reason=? WHERE kind=? AND reason IS NULL",
            (now, reason, kind),
        )

    def poll(self, time, frame):
        """None marks a missed poll. Backdate confirmed outages to the first miss."""
        if not finite(time) or (self.last is not None and time <= self.last):
            raise ValueError("Poll times must be finite and strictly increasing")
        if frame is not None and (not finite(frame.fps) or frame.fps < 0):
            raise ValueError("Invalid frame rate")
        self.last = time
        self.current = frame
        with self.db:
            if frame is None:
                self.slow_since = None  # A missing sample breaks sustained evidence.
                if not self.seen:
                    return
                if self.misses == 0:
                    self.first_miss = time
                self.misses += 1
                if self.misses == 3:
                    for kind in ("fall", "low_fps"):
                        self._close(kind, self.first_miss, "lost_signal")
                    self._open("offline", self.first_miss, time)
                return

            self.seen = True
            self.misses = 0
            self._close("offline", time)
            if frame.alarm:
                self._open("fall", time, time)
            else:
                self._close("fall", time)
            if frame.fps < 30:
                if self.slow_since is None:
                    self.slow_since = time
                if time - self.slow_since >= 10:
                    self._open("low_fps", self.slow_since, time)
            else:
                self.slow_since = None
                self._close("low_fps", time)

    def gauge(self, gauge, value, state):
        """Apply a per-gauge deadband against the last recorded sample."""
        if (
            not gauge
            or state not in {"NORMAL", "WARNING", "DANGER"}
            or not finite(value)
        ):
            return "invalid"
        with self.db:
            prev = self.db.execute(
                "SELECT value, state FROM samples WHERE gauge=? ORDER BY seq DESC LIMIT 1",
                (gauge,),
            ).fetchone()
            if (
                prev
                and state == prev[1]
                and abs(value - prev[0]) <= max(abs(prev[0]) * 0.01, 1e-9)
            ):
                return "within band"
            self.db.execute(
                "INSERT INTO samples(gauge, value, state) VALUES (?, ?, ?)",
                (gauge, value, state),
            )
        return "saved"

    def incidents(self):
        return self.db.execute(
            "SELECT kind, start, confirmed, stop, reason FROM incidents ORDER BY id"
        ).fetchall()

    def metrics(self):
        """Prometheus text format. Exclude stale measurements on the first miss."""
        lines = ["# TYPE robot_up gauge", f"robot_up {int(self.current is not None)}"]
        if self.current is not None:
            lines.extend(["# TYPE robot_fps gauge", f"robot_fps {self.current.fps}"])
        lines.append("# TYPE robot_incidents_total counter")
        for kind, count in self.db.execute(
            "SELECT kind, count(*) FROM incidents GROUP BY kind ORDER BY kind"
        ):
            lines.append(f'robot_incidents_total{{kind="{kind}"}} {count}')
        return "\n".join(lines) + "\n"


def replay(monitor):
    for t in range(0, 27, 2):
        frame = Frame(18 if t < 12 else 40, alarm=12 <= t <= 14)
        monitor.poll(t, None if 16 <= t < 24 else frame)
    for value, state in [
        (100, "NORMAL"),
        (101, "NORMAL"),
        (101, "WARNING"),
        (None, "UNCERTAIN"),
        (103, "WARNING"),
    ]:
        monitor.gauge("A", value, state)


if __name__ == "__main__":
    db = sqlite3.connect(":memory:")
    monitor = Monitor(db)
    replay(monitor)
    print("kind | start | confirmed | stop | reason")
    for row in monitor.incidents():
        print(" | ".join(map(str, row)))
    print(
        "Gauge log",
        db.execute("SELECT value, state FROM samples ORDER BY seq").fetchall(),
    )
    print(monitor.metrics(), end="")
    db.close()
