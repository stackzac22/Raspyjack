#!/usr/bin/env python3
# BLE DF bar meter for the X1's own Bluetooth radio — mirrors what SquatchWatch
# sees over BLE. Feed it `btmon` output; pass the target MAC (or just its OUI).
#
#   sudo rfkill unblock bluetooth
#   bluetoothctl power on
#   (bluetoothctl --timeout 0 scan on >/dev/null 2>&1 &)   # keep LE scan running
#   sudo btmon | python3 -I scripts/blebar.py 00:F4:80:2F:EB:FE
#
# Matches full MAC if given, else the 3-byte OUI prefix (survives MAC rotation).
import sys, re, collections

TARGET = (sys.argv[1] if len(sys.argv) > 1 else "00:F4:80").upper()
OUI    = ":".join(TARGET.split(":")[:3])
LO, HI = -95.0, -35.0
WIDTH  = 50
hist   = collections.deque(maxlen=6)
trendq = collections.deque(maxlen=18)

def hint(d):
    if d >= -45: return "ON IT — look UP (pole/eave)"
    if d >= -55: return "very close"
    if d >= -65: return "close"
    if d >= -75: return "mid — keep moving"
    if d >= -85: return "in range"
    return "weak / wrong way"

def color(d):
    if d >= -50: return "\033[92m"
    if d >= -65: return "\033[93m"
    if d >= -78: return "\033[33m"
    return "\033[91m"
RST = "\033[0m"

def draw(sm, now):
    arrow = "\033[90m== hold\033[0m"
    if len(trendq) >= 6:
        dl = trendq[-1] - trendq[-6]
        if   dl >  1.5: arrow = "\033[92m^^ CLOSER\033[0m"
        elif dl < -1.5: arrow = "\033[91mvv farther\033[0m"
    frac = max(0.0, min(1.0, (sm - LO) / (HI - LO)))
    fill = int(frac * WIDTH)
    c = color(sm)
    bar = c + "#" * fill + RST + "\033[90m" + "-" * (WIDTH - fill) + RST
    sys.stdout.write("\033[H")
    sys.stdout.write(f"  BLE  {TARGET}                       \n\n")
    sys.stdout.write(f"  {c}{sm:6.1f} dBm{RST}  (now {now})   {arrow}        \n\n")
    sys.stdout.write(f"  [{bar}]\n\n")
    sys.stdout.write(f"  -95{' '*(WIDTH-6)}-35\n\n")
    sys.stdout.write(f"  {c}{hint(sm)}{RST}                                   \n")
    sys.stdout.flush()

print("\033[2J", end="")
cur = None
for raw in iter(sys.stdin.readline, ""):
    line = raw.strip()
    m = re.search(r'Address:\s*([0-9A-Fa-f:]{17})', line)
    if m:
        cur = m.group(1).upper()
        continue
    m = re.search(r'RSSI:\s*(-?\d+)\s*dBm', line)
    if m and cur and (cur == TARGET or cur.startswith(OUI)):
        d = int(m.group(1))
        if not (-120 <= d <= 0):
            continue
        hist.append(d)
        sm = sum(hist) / len(hist)
        trendq.append(sm)
        draw(sm, d)
        cur = None
