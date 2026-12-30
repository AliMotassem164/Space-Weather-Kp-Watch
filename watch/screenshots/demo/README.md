# Space Weather Kp Watch · 15-second demo

The MP4 uses 450 frames of 1920×1080 H.264 at 30 fps. The opening and closing show the running Chromium application. The middle ten seconds are a time-compressed presentation of the captured offline execution log, not a Live Mode feed. The Kp 9 finale uses the app's simulation controls independently of the test readings.

## Render again

Run from the repository root on the configured workstation with Node, Python, Playwright Chromium and FFmpeg available. The recorder can also use the Python package `imageio-ffmpeg`. If the loopback application is already running, reuse it. Otherwise build and serve it in a separate terminal.

```powershell
npm.cmd --prefix watch run build
.\watch\.venv\Scripts\python.exe watch/backend/server.py
```

Use a fresh output folder. The default input is the bundled `offline-execution.txt`, containing the actual JSONL events and Spark driver log. No services other than the GUI are required for this replay.

```powershell
$demo = 'watch/screenshots/demo'
python "$demo/record.py" --out runtime/demo-replay
python "$demo/verify.py" runtime/demo-replay
```

## Repeat the pipeline with fresh isolated state

The original `scripts/offline_demo.py` switches the deployed NiFi input and writes to the production topic. The adapter below instead imports `nifi/flow/kp2.json` into a new temporary NiFi container on loopback port 18087, disables the live and generator sources in the copy, and assigns a new test topic. It uses the same fallback data, sample-date convention, six-record replay and Kp 10 rejection case. It reads committed Kafka records and calls `watch/tests/isolated_pipeline.py` to run the project Spark code with separate state. Docker needs the existing `space-weather-net`, Kafka, local NiFi and Spark images, cached Spark jars, and the watch virtual environment.

```powershell
.\watch\.venv\Scripts\python.exe "$demo/offline.py" --sample-date 2024-05-20
# Set $run to the Evidence directory printed by the command.
python "$demo/record.py" --run $run --out runtime/demo-fresh
python "$demo/verify.py" runtime/demo-fresh
```

Each execution keeps its test topic, logs and Spark checkpoints. Only its own temporary NiFi container stops. The recorder checks each payload and recomputes the window means for comparison with the actual Spark rows. The three values shown are committed query updates for the isolated run. Live observations and historical production Spark results are excluded.
