# LEARNING_LOG.md

A running log. Newest phase appended at the bottom. Plain language on purpose.

---

## Phase 0 — Setup check  (2026-06-22)

**What we did**
- Inventoried the system and confirmed the stack is internally consistent.
- Covered LLM coding-assistant basics (how the standing-instructions file persists across sessions, resuming sessions, pointing at files, plan-vs-edit).

**The stack (confirmed sane)**
| Component | Value |
|---|---|
| Ubuntu | 24.04.3 LTS (noble) |
| Environment | Native (not VM/WSL) |
| ROS 2 | Jazzy |
| Gazebo | gz-sim 8.10.0 = **Harmonic** |
| ros_gz | installed (bridge/image/sim/interfaces/demos) |
| Python / OpenCV | 3.12.3 / 4.13.0 |
| GPU | NVIDIA RTX 5060 Laptop, driver 580.142 |

**Mental model**
- Modern Gazebo's engine is "gz-sim". Its number (8.x) and its codename (Harmonic) are the same thing.
- The supported pairing is Jazzy ↔ Harmonic. Ours matches, so we're not fighting version skew.
- `ros_gz` is the bridge layer — it's what lets ROS 2 topics and Gazebo topics see each other.

**Gotchas / notes for later**
- Native machine + real NVIDIA GPU → the OGRE2 "black render" VM trap does NOT apply. A black render later = a real bug, not the known artifact.
- Hybrid-graphics laptops can accidentally render on the Intel iGPU (slow/odd). Only chase this if symptoms appear.
- OpenCV is 4.13 (> 4.7) → in Phase 5 use the modern ArUco API: `getPredefinedDictionary` + `ArucoDetector` (NOT `Dictionary_get`).

**Key commands used**
`lsb_release -a` · `systemd-detect-virt` · `printenv ROS_DISTRO` · `gz sim --version` · `ros2 pkg list | grep ros_gz` · `python3 -c "import cv2; print(cv2.__version__)"` · `nvidia-smi`

---

## Phase 1 — Stack alive  (2026-06-22)

**What we did**
- Wrote a bare world `worlds/room.sdf` (ground + sky + sun, no robot) and launched it → renders in color. Confirmed the engine draws.
- Launched the built-in `diff_drive.sdf` (blue + green vehicles) and drove the blue one via `cmd_vel`.

**Mental model**
- A Gazebo topic is a named channel. `gz topic -l` lists them; they're grouped as `/model/<name>/...`.
- `cmd_vel` carries a Twist (linear + angular vectors). Ground robot only uses `linear.x` (fwd/back m/s) and `angular.z` (turn rad/s). It's a *velocity* — robot keeps moving until you send zeros.
- A robot's drive plugin subscribes to its cmd_vel and spins wheels to match.

**Key commands**
- `gz sim worlds/room.sdf` — launch a world
- `gz topic -l` — list live Gazebo topics (debug cmd #1)
- `gz topic -t /model/vehicle_blue/cmd_vel -m gz.msgs.Twist -p "linear: {x: 0.5}"` — drive; `{x: 0.0}` to stop

**Gotchas**
- This was the *Gazebo-native* cmd_vel (`gz topic`). The ROS-side `ros2 topic pub /cmd_vel` needs the ros_gz bridge — comes later.

---

## Phase 2 — Borrowed robot + camera  (2026-06-22)

**What we did**
- Cloned MOGI-ROS `Week-5-6-Gazebo-sensors` (the mogi_bot 4-wheel robot + camera) into `ros2_ws/src`, `colcon build`.
- Launched `spawn_robot.launch.py` → Gazebo + robot + ros_gz bridge. Drove via ROS `/cmd_vel`. Viewed `/camera/image` in rqt_image_view.

**Mental model**
- A colcon workspace: put packages in `src/`, run `colcon build`, then `source install/setup.bash` so ROS can find them. Re-source after adding a package.
- A launch file starts many processes at once (sim, bridge, robot_state_publisher, etc.).
- The ros_gz bridge maps a ROS topic ↔ a Gazebo topic. Camera enters ROS as `/camera/image`; commands leave ROS as `/cmd_vel`.
- Workflow to "see" a robot's camera: topic exists (`ros2 topic list`) → frames flowing (`ros2 topic hz`) → view it (`rqt_image_view`).

**Key commands**
- `colcon build` / `source install/setup.bash`
- `ros2 launch bme_gazebo_sensors spawn_robot.launch.py rviz:=false world:=empty.sdf`
- `ros2 topic list` (debug #2) · `rqt_image_view` via `ros2 run rqt_image_view rqt_image_view` (debug #5)
- `ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.3}}"` (debug #6)

**Gotchas hit**
- Missing deps surfaced one at a time in launch errors: `topic_tools`, `mogi_trajectory_server` (cloned+built), `robot_localization` (apt). Read the LAST line of a launch error — it names the missing package.
- `home.sdf` / `world.sdf` need Fuel models (dumpster, etc.) not cached → "Failed to load a world". Used `world:=empty.sdf` (0 external models). When a launch collapses, find the FIRST error + the process marked `was required`; the rest is teardown noise.
- `ekf_node` dies with a `symbol lookup error` (robot_localization ABI) but it's NOT required, so the launch survives. We don't use EKF — will strip ekf+trajectory from our own launch in Phase 3.
- `rqt_image_view` bare command not on PATH → use `ros2 run rqt_image_view rqt_image_view`. rqt remembers a stale topic name; hit the refresh button to repopulate the dropdown.
- Broken NVIDIA tensorrt apt repo makes `apt update` fail; install packages directly without `&& apt update`.

---

## Phase 3 + 4 — My robot, my world, marker  (2026-06-22)

**What we did**
- Built our own robot from scratch (`robot/robot.urdf`): square chassis + 4 corner wheels (continuous joints, skid-steer DiffDrive on all 4), front camera + optical frame.
- World `worlds/room.sdf`: checkerboard floor (textured box), Sensors system plugin, and a dynamic cube with ArUco marker id 17 on all 6 faces, placed 1.5 m BEHIND the robot.
- Wrote our own plumbing: `robot/display.launch.py` (RViz preview, no physics) and `robot/spawn.launch.py` (gz + rsp + spawn + bridges).

**Mental model**
- URDF = links + joints (skeleton + appearance for RViz/physics). `<gazebo>` blocks add Gazebo-only stuff (plugins, sensors, textured materials) and are ignored by RViz/check_urdf.
- A drive wheel = a **continuous** joint with **axis 0 1 0** (rolls about Y). Skid-steer = DiffDrive given both left joints and both right joints.
- A camera needs BOTH a `<sensor>` on a link AND the world's `gz-sim-sensors-system` plugin to render. The `optical frame` (rpy -1.5707 0 -1.5707) re-orients to vision convention (Z forward).
- Build order that worked: chassis → wheels → check_urdf → RViz preview → physics plugins → spawn+drive → camera. Validate cheaply at each step.

**Key commands**
- `check_urdf robot/robot.urdf` — validate the link/joint tree fast
- `ros2 launch robot/display.launch.py` — RViz preview (uses joint sliders)
- `ros2 launch robot/spawn.launch.py` — full sim + bridge

**Gotchas hit**
- Textures: a path is resolved **relative to the file it's written in**. `room.sdf` is a real file so relative texture paths work; the robot is spawned from a **string** (`<urdf-string>`), so its texture/mesh paths must be **absolute** (or file://). This bit us on the wheel texture.
- A primitive **cylinder** wraps a texture around its rim — can't put a centered image on the flat cap. To get an image on a round face, use a **UV-mapped disc mesh** (we generated `robot/meshes/disc.obj`) fixed to the wheel face.
- A `<box>` maps the texture onto each of its 6 faces — perfect for an ArUco cube (one textured box = marker on all faces).
- `<gazebo reference="LINK">` material applies to that link's visual(s); giving the disc its own link avoided ambiguity with the wheel's cylinder.

---

## Phase 5 — Detection node  (2026-06-22)

**What we did**
- Wrote `perception/aruco_detect.py`: subscribes `/camera/image` + `/camera/camera_info`, detects the marker, prints `id` + estimated distance. Marker is `DICT_ARUCO_ORIGINAL`, id 17.
- Calibrated `MARKER_LENGTH=0.178 m` (black border = 0.888 of the 0.2 m face, measured from the PNG).

**Mental model**
- ArUco pipeline: image -> grayscale -> `detectMarkers(gray, dictionary, params)` -> corners + ids. Pose: `estimatePoseSingleMarkers(corners, MARKER_LENGTH, K, D)` -> tvec; distance = `||tvec||`. K, D come from `camera_info`.
- The dictionary must match the marker family (we confirmed by running all dicts on the PNG: only `DICT_ARUCO_ORIGINAL` returned id 17).
- OpenCV API fork: 4.6 (system) = legacy `detectMarkers`/`estimatePoseSingleMarkers`; 4.7+ = `ArucoDetector` class.

**The big environment gotcha (NumPy 1 vs 2)**
- `cv_bridge` **segfaulted** (exit 139, no traceback) because `~/.local` had NumPy 2.4.4 shadowing the system NumPy 1.26 that ROS was built against. Lesson: a "core dumped" with no Python traceback = C-extension ABI mismatch, usually NumPy 1↔2.
- Fix without touching the user's NumPy 2: run perception nodes via `perception/run.sh`, which sets `PYTHONNOUSERSITE=1` (ignore `~/.local`) so Python uses system NumPy 1.26 + cv2 4.6. A `--system-site-packages` venv did NOT help (it still loads `~/.local`); a clean venv needs its own `pip install "numpy<2" opencv-contrib-python` (blocked here by no network).

**Key commands**
- `~/PROJECTS/learning-gazebo/perception/run.sh` — runs the node with the env fix baked in
- spin to find marker: `ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist "{angular: {z: 0.5}}"`

---

## Phase 6 — Behavior  (2026-06-22)

**What we did**
- `perception/aruco_chase.py`: a proportional controller publishing `/cmd_vel`.
  - SEARCH: no marker seen for >0.5 s -> spin in place (wz=0.5).
  - CHASE: marker seen -> steer with `wz = -KP_ANG * lateral` (KP_ANG=2.0); drive forward at constant 0.3 m/s once `|lateral| < 0.10`.
  - LUNGE: distance < 0.20 m -> blind forward push for 5 s, then stop + print "collision successful".
- Run with `perception/run.sh aruco_chase.py`.

**Mental model**
- Proportional control: `command = gain * error`. Steering error = marker lateral offset (tvec x); bigger offset -> harder turn. Sign matters (turn toward the marker).
- A simple state machine (search / chase / lunge / done) keeps the logic readable; `last_seen` time + a timeout decides "lost".
- "Center before driving" (only go forward when roughly aimed) avoids spiralling.

**Tuning knobs (top of the file)**
- `SEARCH_WZ, KP_ANG, FORWARD_SPEED, CENTER_TOL, HIT_DIST, LUNGE_TIME` — all named constants, easy to retune.
