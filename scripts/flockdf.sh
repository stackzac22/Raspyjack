#!/usr/bin/env bash
# GhostESP WiFi direction-finding bar.
# Streams GhostESP's channel-locked capture into tshark, filters one MAC,
# and drives scripts/rssibar.py as a live hot/cold meter.
#
#   scripts/flockdf.sh 02:f4:8d:2f:eb:fe 6
#   scripts/flockdf.sh <MAC> [channel=6] [port=/dev/ttyUSB0] [baud=460800]
#
# Needs: ghostesp_extcap.py installed in ~/.local/lib/wireshark/extcap/,
# and GhostESP flashed on the board (CYDDualUSB / Development-deki confirmed).
set -u
MAC="${1:?usage: flockdf.sh <MAC> [channel] [port] [baud]}"
CH="${2:-6}"
PORT="${3:-/dev/ttyUSB0}"
BAUD="${4:-460800}"
EXT="$HOME/.local/lib/wireshark/extcap/ghostesp_extcap.py"
HERE="$(cd "$(dirname "$0")" && pwd)"
BAR="$HERE/rssibar.py"
FIFO="$(mktemp -u)"; mkfifo "$FIFO"

cleanup(){ kill "$EPID" 2>/dev/null; rm -f "$FIFO"; }
trap cleanup EXIT INT TERM

echo "GhostESP DF: MAC=$MAC ch=$CH port=$PORT baud=$BAUD"
echo "(board reboots on connect; bar paints after ~5s. Ctrl-C to stop.)"

# writer: GhostESP -> fifo, locked to the Flock's channel for steady RSSI
python3 "$EXT" --capture --fifo "$FIFO" --port "$PORT" --baud "$BAUD" \
    --capture-type wifi --channel-lock "$CH" 2>/dev/null &
EPID=$!

# reader: fifo -> tshark (filter the one MAC) -> bar
tshark -i "$FIFO" -l -Y "wlan.addr==$MAC" \
    -T fields -e wlan_radio.signal_dbm 2>/dev/null \
  | python3 -I "$BAR"
