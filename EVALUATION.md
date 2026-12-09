# Evaluation: is the concurrent review fan-out actually concurrent?

**Yes, since the flow moved to `agent_call_async`. Before that it was not**, although
the README first said so. With an instant mock you cannot tell overlap from serial, so
`concurrency_probe.py` gives the reviewers real latency and measures:

```
$ python concurrency_probe.py
Two reviewers, 0.6s each: concurrent ~0.6s, serial ~1.2s
  agent_call_async  0.60s  CONCURRENT  (the flow as written)
  agent_call        1.20s  SERIAL
```

## Why the call matters

Nodus's scheduler runs coroutines cooperatively on one thread, and moves on only when a
coroutine yields. `agent_call` runs the handler inline, so it holds that thread until the
model answers, and two of them in two coroutines run one after the other. `spawn` and a
fan-in channel gave the *structure* of concurrency without the overlap.

`agent_call_async` runs the handler on a thread and yields until it answers, so the other
review runs meanwhile.

## History

The first version of this showcase used `agent_call`, claimed the reviews overlapped,
then measured that they did not. Nodus had no async agent call at the time; that was
[Nodus #294](https://github.com/Masterplanner25/Nodus/issues/294), since closed.

`test_showcase.py` pins both rows without a clock: each reviewer waits for the other,
which works only if both are running.
