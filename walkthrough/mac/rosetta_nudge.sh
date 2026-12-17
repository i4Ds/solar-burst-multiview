#!/bin/bash
# Runs inside the container `paircars` as user paircars; started and stopped by jupyter.sh.
#
# Why: under Rosetta (macOS 27.0.1, Dec 2026) the x86 Jupyter kernel sometimes deadlocks in Rosetta's own
# locking: all threads wait in futex calls and the kernel never answers ("Kernel didn't respond", the
# notebook hangs). Pausing and resuming the process (SIGSTOP + SIGCONT) interrupts those waits and it
# carries on; this was tested on 17 Dec 2026.
#
# What: every 5 s, each Python process of this user (the Jupyter server and its kernels) that used less
# than 1 % CPU in the last 5 s gets SIGSTOP and SIGCONT. Busy processes are never touched, and child
# programs (wsclean, CASA tools) are not touched at all. For a healthy idle process this changes nothing:
# its waits are simply restarted.
declare -A last
while true; do
  for p in $(pgrep -u "$(id -u)" -f "bin/python"); do
    [[ -r /proc/$p/stat ]] || continue
    t=$(awk '{print $14 + $15}' "/proc/$p/stat" 2>/dev/null) || continue
    if [[ -n ${last[$p]:-} && $(( t - ${last[$p]} )) -lt 5 ]]; then   # < 5 ticks of 10 ms in 5 s = < 1 % CPU
      kill -STOP "$p" 2>/dev/null && kill -CONT "$p" 2>/dev/null
    fi
    last[$p]=$t
  done
  sleep 5
done
