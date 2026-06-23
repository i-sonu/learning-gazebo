# JARGON.md — glossary

One plain sentence per term, defined the first time it came up. Reread anytime.

## Phase 0
- **gz-sim** — the simulator engine inside modern Gazebo; its version number (8.x) and codename (Harmonic) are two labels for the same release.
- **Gazebo Harmonic** — the modern Gazebo release that pairs with ROS 2 Jazzy (= gz-sim 8.x).
- **ros_gz** — the set of bridge packages that let ROS 2 topics and Gazebo topics talk to each other; without it your ROS nodes can't see the sim.
- **OGRE2** — the 3D rendering engine Gazebo uses; on VMs/WSL it can render all-black (a known trap), but not on native machines with a real GPU.
- **ArUco** — square fiducial markers (like simple QR-ish tags) that a camera can detect to get an ID and estimate distance/pose.

## Phase 1
- **SDF** — the XML format describing a Gazebo world or model (Simulation Description Format).
- **world** — the top-level SDF container: physics, lighting, ground, and anything spawned in.
- **topic** — a named channel that nodes publish/subscribe messages on.
- **cmd_vel** — the velocity-command topic; carries a Twist (linear + angular). Ground robot uses `linear.x` and `angular.z` only.
- **Twist** — a message with two 3D vectors, `linear` and `angular` (velocities).
- **drive plugin** — code attached to a robot that subscribes to cmd_vel and turns the wheels accordingly.

## Phase 2
- **colcon workspace** — a folder with `src/` where ROS 2 packages live; `colcon build` compiles them, then you `source install/setup.bash` to use them.
- **package** — the unit of ROS 2 code (has a `package.xml`); a workspace holds many.
- **launch file** — a Python script that starts many nodes/processes together with one `ros2 launch` command.
- **URDF** — robot description: links (rigid parts) + joints (connections).
- **node** — a single running ROS program that publishes/subscribes topics.
- **ros_gz bridge** (`parameter_bridge`) — maps a ROS topic ↔ a Gazebo topic so the two systems exchange messages.
- **spawn** — insert a model into a running Gazebo world (here via the `ros_gz_sim create` node).
- **robot_state_publisher** — node that reads the URDF + joint states and publishes the robot's TF (coordinate frames).
- **rqt_image_view** — GUI to view any ROS image topic; debug command #5.

## Phase 3 + 4
- **joint origin** — the x/y/z (+rpy) offset placing a child link relative to its parent; how wheels/camera get positioned.
- **continuous joint** — a revolute joint with no angle limit; spins forever (drive wheels).
- **fixed joint** — rigid connection, no motion (camera, face discs).
- **inertia / inertial** — mass + 3×3 matrix for how a link resists spinning; wrong values make the robot jitter/sink/fly.
- **DiffDrive (system plugin)** — gz plugin that reads `/cmd_vel` and spins the wheel joints; skid-steer = give it both left + both right joints.
- **system plugin** — C++ Gazebo loads to add behavior (Physics, SceneBroadcaster, Sensors, DiffDrive).
- **`<gazebo reference="link">`** — URDF extension attaching Gazebo-only properties (textured material, sensor) to one link.
- **albedo map** — texture image giving a PBR material its base color (floor, wheel disc, marker cube).
- **mesh** — a 3D shape from a file (e.g. our `disc.obj`) with UV coords; used when primitives can't express the shape/texture.
- **UV coordinates** — per-vertex 2D coords saying where on the texture image each point of a mesh maps.
- **camera sensor** — `<sensor type="camera">` on a link; needs the world's Sensors system to actually render frames.
- **optical frame** — camera-vision frame convention (Z forward, X right, Y down); `camera_info` and OpenCV expect it.
- **static vs dynamic** — `static=true` is bolted in place; dynamic models obey physics and can be pushed (our marker cube).

## Phase 5
- **cv_bridge** — converts between ROS `Image` messages and OpenCV arrays.
- **ArUco dictionary** — the family/codebook a marker belongs to (ours: `DICT_ARUCO_ORIGINAL`); the detector must be told the right one.
- **camera_info** — message with the camera matrix `K` (focal lengths, optical center) + distortion `D`; required for pose/distance.
- **estimatePoseSingleMarkers** — legacy OpenCV call returning each marker's rotation/translation vectors from its corners + `K`,`D` + real marker size.
- **tvec** — translation vector from camera to marker; its length is the distance.
- **ABI mismatch** — a compiled C-extension built against one library version crashing on another (here NumPy 1 vs 2) → segfault with no Python traceback.
- **PYTHONNOUSERSITE** — env var; when `1`, Python ignores `~/.local` packages (used to dodge the NumPy 2 shadowing).

## Phase 6
- **proportional (P) control** — `command = gain × error`; the further off-target, the stronger the correction (our steering and approach).
- **gain (Kp)** — the multiplier on the error; too low = sluggish, too high = oscillates/overshoots.
- **error** — how far you are from the goal (here: marker's lateral offset, or distance above the stop threshold).
- **state machine** — code that's in exactly one mode at a time (search / chase / lunge / done) and switches on conditions.
- **/cmd_vel publisher** — a node that *sends* velocity commands (vs. the bridge/robot that consumes them).
- **search / center / approach / hit** — the four behaviors: spin to find, turn to aim, drive forward, stop at the target.
