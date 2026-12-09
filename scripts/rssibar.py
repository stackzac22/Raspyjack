#!/usr/bin/env python3
# Flock DF bar meter. Feed it radiotap dBm on stdin, one value (or comma list) per line:
#   sudo tshark -i wlx9cefd5f64741 -l -Y "wlan.addr==00:f4:80:2f:eb:fe" \
#       -T fields -e radiotap.dbm_antsignal 2>/dev/null | python3 -I rssibar.py
import sys, re, time, collections

LO, HI = -90.0, -30.0          # bar scale: -90 (far) .. -30 (on top of it)
WIDTH  = 50
hist   = collections.deque(maxlen=8)   # smoothing window
trendq = collections.deque(maxlen=20)  # ~last readings for rise/fall
last_t = 0.0

def parse(line):
    # dbm_antsignal can be "-63" or "-63,-65" (multi-antenna) -> take strongest
    vals = [int(x) for x in re.findall(r'-?\d+', line)]
    vals = [v for v in vals if -100 <= v <= 0]
    return max(vals) if vals else None

def hint(dbm):
    if dbm >= -35: return "ON IT — look UP (pole/eave)"
    if dbm >= -45: return "very close"
    if dbm >= -55: return "close"
    if dbm >= -65: return "mid — keep moving"
    if dbm >= -75: return "in range"
    return "weak / wrong way"

def color(dbm):
    if dbm >= -45: return "\033[92m"   # green
    if dbm >= -60: return "\033[93m"   # yellow
    if dbm >= -72: return "\033[33m"   # orange-ish
    return "\033[91m"                  # red
RST = "\033[0m"

print("\033[2J", end="")  # clear
# NB: iterate via readline(), not `for raw in sys.stdin` — the latter uses a
# read-ahead buffer that stalls a live pipe until ~8KB accumulates.
for raw in iter(sys.stdin.readline, ""):
    d = parse(raw)
    if d is None:
        continue
    hist.append(d)
    sm = sum(hist) / len(hist)        # smoothed dBm
    trendq.append(sm)
    arrow = "  "
    if len(trendq) >= 6:
        delta = trendq[-1] - trendq[-6]
        if   delta >  1.5: arrow = "\033[92m^^ CLOSER\033[0m"
        elif delta < -1.5: arrow = "\033[91mvv farther\033[0m"
        else:              arrow = "\033[90m== hold\033[0m"
    frac = (sm - LO) / (HI - LO)
    frac = max(0.0, min(1.0, frac))
    fill = int(frac * WIDTH)
    c = color(sm)
    bar = c + "#" * fill + RST + "\033[90m" + "-" * (WIDTH - fill) + RST
    # redraw in place
    sys.stdout.write("\033[H")        # home
    sys.stdout.write("  FLOCK 00:F4:80:2F:EB:FE  ch6            \n\n")
    sys.stdout.write(f"  {c}{sm:6.1f} dBm{RST}  (now {d})   {arrow}        \n\n")
    sys.stdout.write(f"  [{bar}]\n\n")
    sys.stdout.write(f"  -90{' '*(WIDTH-6)}-30\n\n")
    sys.stdout.write(f"  {c}{hint(sm)}{RST}                                  \n")
    sys.stdout.flush()
