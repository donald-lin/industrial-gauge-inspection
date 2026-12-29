# Robot monitoring lab

**[Watch the robot inspect a gauge · 22 s](https://youtu.be/6RnczEzJYv0)**  ·  [Watch the fall detection demo · 12 s](https://www.youtube.com/watch?v=PV0XC2tC0Ik)  ·  [Read the monitor](monitor.py)

The robot reports a fall at 12 seconds. Four seconds later its telemetry disappears. **Did the person recover, or did the monitor simply lose sight of the robot?**

I built this offline version of my monitoring service to explore that distinction. A Python replay turns two-second polls into SQLite incidents and Prometheus text metrics. The videos show the robot that motivated the work. The trace below uses synthetic data.

![A low frame rate starts at 0 seconds and is confirmed at 10. A fall alarm starts at 12. An outage starts at 16 and is confirmed at 20.](trace.svg)

## Reproduce the trace

Run from the repository root with Python 3.10+. No installation or device access is required.

```sh
python3 monitor.py
python3 -m unittest -v
```

The example uses an in-memory database. It prints the incident table, saved gauge readings and a Prometheus snapshot to the terminal.

| Incident | First observed | Confirmed | End | Reason |
| --- | ---: | ---: | ---: | --- |
| Low FPS | 0 s | 10 s | 12 s | Frame rate recovered |
| Fall alarm | 12 s | 12 s | 16 s | Lost signal, outcome unknown |
| Offline | 16 s | 20 s | 24 s | Telemetry resumed |

### Keep onset and confirmation separate

The first missed poll immediately sets `robot_up` to zero and removes the stale FPS reading. After three misses at 16, 18 and 20 seconds, the monitor records an outage starting at 16 seconds. A device that has never connected cannot trigger an outage. Low FPS requires ten seconds below 30 FPS with no missing samples.

A partial unique index allows one open incident per type. On restart, the single writer marks unfinished incidents with reason `restart` and leaves the end time unknown. This protects the distinction between a confirmed recovery and the end of observation.

### Keep small changes from hiding drift

For each gauge, compare the next valid reading to the **last saved** value. Log a change in state immediately. For an unchanged state, save only when the absolute difference exceeds 1% of the last saved magnitude, with a floor of 1e-9.

| Reading | State | Action |
| ---: | --- | --- |
| 100 | Normal | Save the first sample |
| 101 | Normal | Skip at the 1% boundary |
| 101 | Warning | Save the transition |
| Missing | Uncertain | Reject |
| 103 | Warning | Save the change |

The [tests](test_monitor.py) exercise accumulated drift, invalid values, independent instruments, short slowdowns, outages, stale metrics and recovery after a restart. The 1% band is a logging choice. Sensor calibration and process control require separate validation.

## Boundaries

The public replay uses one writer for one device and emits text on demand. It leaves out live polling, dashboards, deployment configuration and maintenance records. For the upstream vision decision, see the [rescue robot replay](https://github.com/donald-lin/edge-ai-rescue-robot). For an example of rejecting unreliable measurements before logging, [try the gauge reader](https://donald-lin.github.io/gauge-reader.html).
