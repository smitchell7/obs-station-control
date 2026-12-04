# obs-station-control

## What It Is

A lightweight local web server and browser UI suite for running a three-computer OBS Studio production setup over a LAN:

- **Computer 1 (Linux Host):** Runs OBS Studio (with `obs-ptz`, `obs-websocket`, and `downstream-keyer`), handles physical camera PTZ control via a USB gamepad, and hosts the web server (`server.py`) via Docker Compose.
- **Computer 2 (Monitor Station):** Browser view (`/monitor`) showing camera screenshot previews, live tally borders, and preset buttons.
- **Computer 3 (Program Station):** Browser view (`/program`) for editing the YAML program, jumping to items, tracking segment and service timers, stepping lyrics, uploading the shared speaker overlay PNG, and triggering overlays.

---

## How to Start the Webserver

1. **Configure `program.yaml`:** Set `settings.obs_ws_url` to Computer 1's LAN IP (for example `ws://192.168.1.100:4455`), along with your OBS WebSocket password, camera source names, and Downstream Keyer slot/scene names.
2. **Add OBS Browser Sources (on Computer 1):** Point your `1920x1080` speaker and lyrics Browser Sources to `http://127.0.0.1:8080/static/speaker.html` and `http://127.0.0.1:8080/static/lyrics.html`, and enable `obs-websocket` on port `4455`.
3. **Start the container:** Run `docker compose up -d --build` from the project root on Computer 1.

`./program.yaml` and `./static/` are volume-mounted into the container so program edits and uploaded transparent PNGs persist across restarts.

---

## What to Do on Other Computers

Neither Computer 2 nor Computer 3 needs OBS Studio or any local app installed—just a web browser on the same local network:

- **Chooser:** Open `http://<computer-1-ip>:8080/` to pick between **Monitor** and **Program**.
- **Computer 2 (Monitor):** Open `http://<computer-1-ip>:8080/monitor` to view camera previews, live status, and preset buttons. Keep physical joystick control on Computer 1.
- **Computer 3 (Program):** Open `http://<computer-1-ip>:8080/program` to manage the rundown, timers, lyrics (`Space` / `Left` / `Right`), speaker PNG uploads, and overlay visibility.
