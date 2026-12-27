# Apex for Assetto Corsa

## Windows setup

Use 64-bit Python 3.10 with Tk. In this folder run `python -m pip install -r requirements.txt` and then `python app.py` for the demo or webcam preview. The .cmd shortcuts assume Python is installed in `C:\Program Files\Python310`.

For virtual controller output, install vgamepad and its ViGEmBus dependency separately. The Windows vgamepad installer can launch a driver installer. See the driver notes below. The optional CSP steering tuner goes in the game folder under `apps/lua/ApexSteering`.

Run `python checks.py` and `python ds4_test.py` for offline checks. Some additional developer tests require local webcam clips, a marker photo or a local Lua runtime. Private recordings and settings are excluded.

Double-click **Start Apex.cmd**. The moving demo runs generated camera images through the real marker detector. Demo cannot transmit controls. Recording is off by default. Nothing is uploaded.

## First drive

1. Connect your physical Xbox controller first. Select its Pad number (0 to 3) in Apex and verify that pressing the triggers changes LT and RT. Stop other gamepad remappers before setup.
2. Your existing hand-drawn marker works as-is. Apex automatically checks the ink pattern if standard ArUco detection misses. For a new marker, tape Marker.png flat on the battery cover, facing the camera. Print at 100% and measure the black square (42 mm), or draw 7 mm cells with a white margin. Black = B, white = W.

       BBBBBB
       BWBWWB
       BBWBWB
       BBBWWB
       BBBWBB
       BBBBBB

3. Choose camera 0 and press Start camera. Try 1 or 2 if necessary. Close competing webcam apps and check Windows camera privacy access for desktop apps. Use even bright light, avoid reflections, and aim for 90 to 120 pixels or more across the marker. Green edges and a gold corner confirm detection. Keep fingers clear. Reposition the laptop if the battery cover is nearly edge-on.
4. Hold straight at normal playing height. Press C with Apex focused or click Center. Turn comfortably to either side, hold steady and click Set full turn, or set the slider manually. Return to center. Right should give positive LX. Use Invert if needed. Recenter after moving the camera or changing grip. Center is session-only. Range, smoothing, deadzone, invert and device numbers save on normal exit.
5. Choose DS4 (default on first run after this update) or Xbox 360 and click **Enable output**. Changing modes stops the active output. The choice is saved on normal exit. Both forward Xbox buttons, triggers, left Y and right stick, with camera steering replacing left X.
6. In joy.cpl check the new controller. DS4 may appear as Wireless Controller. In Content Manager use the wheel/custom controls screen and bind steering again using the DS4 horizontal stick, then bind pedals and buttons from that same device. Existing Xbox bindings do not automatically transfer. Xbox A/B/X/Y map to Cross/Circle/Square/Triangle. View and Menu map to Share and Options. Guide, touchpad and rumble are not forwarded.
7. Verify steering and pedals before driving. The physical Xbox controller stays visible unless hidden separately. Stop or Esc with Apex focused removes the virtual output. Re-enable after a disconnect.

### Feedback protection

DS4 mode reads only the Xbox slot selected before creating the virtual HID controller. It stops if XInput slots change, including when a remapper adds a new Xbox device. F8 reports the signed steering command before DS4 conversion. Windows XInput readback is unavailable for DS4.

In Xbox mode, the ViGEm player index reported 0 while Windows added slot 1. Apex snapshots XInput before attachment and requires exactly one new slot while all prior slots remain. It sends two brief small right-stick values and neutral to that new device and verifies the reports through Windows. It refuses missing, ambiguous, mirrored or unresponsive devices. This check is performed before forwarding any input. Do not hot-swap devices while driving. XInput cannot identify a slot replaced between polling cycles.

## Diagnostics and limits

* Full lock is symmetric. Reduce smoothing for quicker input, increase for noisy edges. Capture to pose starts after camera read and excludes preview rendering, camera buffering and game latency. The app requests 1280 × 720 and consumes the latest available frame.
* Center calibration estimates the local perspective transform from the four corners. It cancels fixed camera tilt and foreshortening for roll in the marker plane. Turning the face away, large translations, lens distortion, bent paper and motion blur reduce accuracy. Keep the marker facing the same direction as you roll.
* By default, after 80 ms without an accepted pose, steering fades toward zero. At 240 ms the app sends a neutral report including released triggers and buttons. Identical frozen frames do not renew tracking. Steering resumes automatically when tracking returns. Buffered frames with changing noise can still look fresh.
* Existing environment here uses 64-bit Python 3.10, OpenCV 4.8.1 with aruco, NumPy 1.24.3, Pillow 10.2, Tk, vgamepad 0.1.0 and [ViGEmBus](https://github.com/nefarius/ViGEmBus/releases). ViGEmBus is a retired driver. No installation needed on this PC. A bus access error can mean a restricted environment or missing driver. Use the normal launcher. Some vgamepad installers bundle a driver.
* Run python checks.py for synthetic tests and python -X utf8 app.py --smoke for a brief UI test.


### Laptop webcam tracking

Restart Apex after updates. Start camera and hold the controller at your usual position. The preview lists the marker top edge and shortest edge in camera pixels. These can differ substantially at a side angle. Press C once you see a steady outline. Test a slow sweep in preview with output off.

Apex checks local contrast and fits the outer edges when the ink looks blurred. Between full searches it estimates motion from the previous image and checks the ID 0 pattern against the current pixels. Motion alone cannot refresh the last accepted timestamp. Default fade and neutral timings are unchanged. If Searching persists, a short webcam sample from that exact angle would help distinguish lighting, occlusion and blur.

Run python checks.py for regressions. The optional webcam_test.py takes the original portrait path as its argument and simulates three exposure, blur and angle combinations entirely in memory.

### Recording a real dropout

Keep output off. Start camera and press C at your normal straight position when the outline is steady. This learns the handmade marker for this session. While still centered click **Record dropout (local crops)**. Repeat the left turn and return to center. Keep the marker in view for three seconds after the loss. Wait for **Saved in diagnostics**. Click Save clip now if you need to end early. Each recording requires another click to arm.

The recorder keeps up to 1.3 seconds before a missed detection and roughly 3 seconds after it, capped at 180 frames. Short gaps below 120 ms reset the trigger. Stop, closing or recentering finishes the current clip. A fixed grayscale square around the arming position (up to 480 pixels wide) can include fingers and nearby background. No audio. The local diagnostics folder contains compressed .npz files with crops, calibration, times, settings and live tracking results. Delete individual files there when finished. If the controller moves outside the crop the replay will miss that motion.

Double-click **Replay Dropout.cmd** to see the most recent clip and compare original and replay detections. Esc exits replay. The cropped replay can differ from full-frame processing. For regression checks, use a same-name .csv beside a clip with header frame,visible and reviewed zero-based frame numbers with 1 for a visible target or 0 for a covered or absent target. Run python dropout.py for the latest clip or supply its path. A disagreement fails the test. Do not treat previous detector output as ground truth.

### Optional steering hold

**Hold LX on loss (0.5 s)** starts off every launch. Enable before connecting output. It keeps the last steering value for up to 500 ms from the last verified pose, then fades to zero by 660 ms. All other virtual controls neutralize at 240 ms even with hold enabled. LOST appears at 80 ms. The camera cannot see corrections during a dropout, so you might keep turning after straightening your hands. Reacquisition blends steering from the current output over about 100 ms. Physical or virtual pad disconnect and Stop/Esc (Apex focused) override hold. The default remains fade after 80 ms and full neutral at 240 ms.

### Live steering diagnostics

Launch Start Apex.cmd. In Apex check Live console log (text only) or press F8 with Apex focused. Watch the original launch console. Repeat to stop. This starts off each launch and saves no files or images. Record dropout is independent and can remain off. The queue drops lines if the terminal stalls.

Up to ten samples per second show local time, tracking or loss mode, age since last accepted pose, ID top/shortest edge in pixels, latest raw and filtered degrees, accepted raw angle span and missed/rejected counts since the last sample. On missing frames the filtered value remains the last estimate. Use frameAge to identify a stalled feed. Times other than the wall clock are milliseconds.

cam is the steering percentage before the loss policy. LX is the resulting camera command in signed stick units. With Xbox enabled, pad shows physical -> virtual slot, sent is the preceding bridge report and win is Windows XInput readback on the next poll. pollAge measures how old that observation is. The bridge runs asynchronously so LX and sent can differ briefly. Windows readback does not measure Content Manager or in-game processing. In preview pad=OFF is expected.

To isolate jitter hold center, rotate slowly right and back, then left and back. Compare raw and span against filt, check miss/rej and LOST states, then compare sent and win. Run python log_test.py for offline checks.

### Tracking while minimized

Camera capture, tracking and Xbox updates run independently of the Tk preview. Minimizing skips drawing the preview. Recorder status refers only to the optional cropped diagnostic. The Xbox status below the preview shows the active mapping.

F8 includes VISIBLE or MIN. camFPS estimates distinct frames returned by the camera, fps measures frames processed by tracking, and proc measures elapsed milliseconds from capture to pose. These rates describe recent frames. If no frames arrive, frameAge increases even if the last rate still appears normal. A growing age with a small frameAge indicates missing or rejected poses. Both the bridge watchdog and hold limit still use original capture timestamps.

window_test.py uses the local December 27 clip, a 30 Hz replay of tracked crops on a 720p background, and a simulated output sink. It compares normal, minimized, and minimized with injected GUI stalls. pipeline_test.py checks saved center frames and loss to neutral without opening the webcam or creating a virtual pad. Both require the local clip.

