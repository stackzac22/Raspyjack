# Fleet ⇄ Wardrive Go over Meshtastic

Wardrive Go (store build 2.29+) chats over a Meshtastic radio paired to the
phone. The fleet joins that chat by putting **its own** Meshtastic radio on the
Pi, sharing one private channel with the phone's radio.

```
 phone (Wardrive Go) ─BLE─ Heltec V3 ─LoRa─ Pi's radio ─BLE or USB─ mesh_bridge.py ─ MQTT ─ Home Assistant
                                                                  ▲
                         signot/squachwatch/+/detection, kismet/alerts/wifi
```

The Pi can't share the phone's radio. Meshtastic gives each incoming packet to
one connected client, so the Pi and Wardrive Go would each lose messages.

## 1. The Pi's radio
Either radio works:

- **GhostESP** (what RagnarPwn uses): a Heltec Wireless Stick V3 flashed with
  upstream [GhostESP-Revival](https://github.com/GhostESP-Revival/GhostESP)'s
  `HeltecV3` release (v2.2.3-pre4 or later). It is GhostESP and a Meshtastic
  node in one firmware. Over its serial CLI: `lora set region us915`,
  `lora start`, `lora autostart meshtastic`. GhostESP serves the Meshtastic
  API **only over BLE** (it advertises as `Ghost-XXXX`), so the bridge
  connects over BLE. Its screen is cropped on the Wireless Stick because the
  build targets the V3's 128x64 OLED, and the SD card doesn't mount.
- **Stock Meshtastic** on any Heltec, over USB serial (`MESH_PORT`).

Use the **same region and modem preset** as the phone's radio.

### GhostESP over BLE: what to know
- Use the onboard adapter (`MESH_BLE_ADAPTER=hci0`). Ragnar uses the USB
  dongle (hci1).
- After a client disconnects uncleanly, GhostESP stops advertising until it
  reboots. If the stick is plugged into the Pi, set `MESH_BLE_RESET_PORT` to
  its `/dev/serial/by-id/...` port. The bridge then pulses EN through the
  USB-UART to reboot it before reconnecting. Otherwise power-cycle the stick.
- Opening the stick's serial port reboots it. Nothing else on the Pi should
  open that port.
- meshtastic-python 2.7.x deadlocks in `BLEInterface.close()` after a
  disconnect. The bridge's `SafeBLE` subclass reports the drop without calling
  `close()`. If you use the `meshtastic --ble` CLI by hand, expect it to hang
  on exit; Ctrl-C is safe.
- One BLE client at a time: stop the bridge before you use `meshtastic --ble`.

## 2. The private channel
Add a secondary channel `signot` with a random PSK. Don't change the primary.
```bash
# stock Meshtastic over USB
meshtastic --port /dev/serial/by-id/<pi-radio> --ch-add signot
meshtastic --port /dev/serial/by-id/<pi-radio> --info            # channel URL
# GhostESP over BLE (stop the bridge first)
meshtastic --ble <addr> --ch-add signot
```
On the phone, in Wardrive Go → Meshtastic radio settings, add the `signot`
channel with the same name and PSK (or open the channel URL). Don't change the
primary channel.

## 3. Run it
```bash
sudo cp deploy/mesh/signot-mesh-bridge.env.example /etc/default/signot-mesh-bridge
sudo $EDITOR /etc/default/signot-mesh-bridge   # MESH_PORT or MESH_BLE(+_ADAPTER,_RESET_PORT), MESH_MY_NODES, MESH_DRY_RUN=0
sudo cp deploy/mesh/signot-mesh-bridge.service /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now signot-mesh-bridge
journalctl -u signot-mesh-bridge -f
```
The bridge must be the only client of the radio (serial port or BLE link).
Don't start Ragnar's Mesh tab on the same radio.

## What goes where
| Direction | Topic / channel | Notes |
|---|---|---|
| mesh → MQTT | `signot/mesh/nodes/<id>` (retained) | name, hw, lat/lon/alt, battery, snr, hops |
| mesh → MQTT | `signot/mesh/messages` | every text heard: `{from, from_name, channel, text, rx_snr, ts}` |
| mesh → HA | sensors *Mesh nodes heard* and *Last mesh message*; a device_tracker per `MESH_MY_NODES` id | the phone's radio position shows on the HA map |
| fleet → mesh | `signot` channel only | SquachWatch `new` hits of FLOCK, AXON, ALPR, SKIMMER, DRONE, RAVEN, META, HACKER, DEAUTH, EVIL TWIN and MY ALERT; Kismet alerts of severity ≥ 7 or deauth/spoof/rogue |

Airtime guard: one alert per (source, type, MAC) every 30 min, and at most one
message a minute (bursts of 3). Anything over that becomes one
"+N more fleet alerts (see HA)" message. If the radio has no secondary channel
named `signot`, the bridge never transmits.
