# LLM_DRIVER_PLAYBOOK.md

How to drive an LLM coding assistant through a **Gazebo + ROS 2 + vision**
project — start to finish — and judge for yourself whether each result actually
works. You do **not** need to write the code alone. You need to know the
*order*, the *vocabulary*, and *which command tells you the truth*. Pair this
with `JARGON.md`.

---

## 0. Mindset
- You are the **director**, the LLM is the **hands**. Your job: pick the next
  small step, run the inspection command, and decide "good / not good".
- **One step at a time.** Refuse big-bang "build it all" answers — they hide
  where things break. After each step, *look* before moving on.
- **Trust commands, not vibes.** "It looks done" is not done. A topic existing
  is not data flowing. Always verify with one of the 6 commands below.

---

## 1. The standard workflow (the order that works)
Do these in order. Don't start a phase before the previous one is *verified*.

0. **Check the stack is consistent.** ROS 2 Jazzy ⇄ Gazebo Harmonic (or Humble ⇄
   Fortress). Mismatched versions waste days. Confirm before building anything.
1. **Prove the simulator is alive.** Launch a *built-in* demo world, drive a
   demo robot from the terminal. Goal: a window renders **in colour** and a
   robot moves. (If it can't do this, nothing else matters yet.)
2. **Borrow a working robot+camera.** Clone a known-good example for your *exact*
   stack, spawn it unmodified, see its camera in `rqt_image_view`. This proves
   the camera→ROS pipeline before you touch anything.
3. **Build your own robot + world.** A URDF robot (chassis + wheels + camera) and
   a simple world. Validate cheaply at every step (see §4).
4. **Add the target** (marker / object the robot must find).
5. **Perception node.** Subscribe to the camera, detect the target, print what
   you detect (ID + distance). Get *printing* working before *acting*.
6. **Behavior node.** Turn detection into motion: search → center → approach →
   stop, with simple proportional control.
7. **Harden + write it down.** Fix edge cases; keep a learning log + glossary.

**Golden rule:** *detect before you act, print before you drive, borrow before
you build, verify before you advance.*

---

## 2. Key files & what each is for
This is the shape of a project like ours — ask the LLM to set up the same.

| File / folder | What it is | You'll edit it when |
|---|---|---|
| `worlds/room.sdf` | the **world**: ground, lighting, physics + sensor system plugins, and objects (our marker cube) | changing the scene, floor, or objects |
| `worlds/materials/textures/` | image textures (floor, marker) referenced by the world | adding/replacing a texture |
| `robot/robot.urdf` | the **robot**: links + joints (chassis, wheels, camera) + `<gazebo>` blocks (DiffDrive plugin, camera sensor, textures) | changing the robot body, drive, or sensors |
| `robot/meshes/` | custom shapes primitives can't express (our wheel-face disc) | needing a shape/texture a box/cylinder can't do |
| `robot/display.launch.py` | RViz preview of the URDF, **no physics** | sanity-checking robot geometry fast |
| `robot/spawn.launch.py` | the real launch: starts Gazebo + the world, publishes the robot, **spawns** it, and **bridges** ROS⇄Gazebo topics | changing what gets started or which topics are bridged |
| `perception/aruco_detect.py` | read-only **detector**: prints marker ID + distance | debugging detection |
| `perception/aruco_chase.py` | the **behavior**: search/center/approach/hit | tuning the robot's behavior |
| `perception/run.sh` | wrapper that runs a node with the env fix (`PYTHONNOUSERSITE=1`) | running any perception node |
| `LEARNING_LOG.md` / `JARGON.md` | your memory across sessions | after every phase |

**Mental model of how it fits:** Gazebo simulates physics + renders the camera.
The **ros_gz bridge** copies topics between Gazebo and ROS. Your Python nodes
live on the ROS side: they read `/camera/image`, think, and publish `/cmd_vel`,
which the bridge feeds back to Gazebo's **DiffDrive** plugin, which spins the
wheels. URDF describes the robot; SDF describes the world.

---

## 3. How to prompt the LLM well (per stage)
General pattern that works:
> "We're on step X. Do ONE thing: <the smallest next change>. Explain in 2–3
> sentences first, base it on a known-good example if possible, then give me one
> command to verify it. Wait for my output."

Stage-specific prompts:
- **Stack check:** "Inventory my system (Ubuntu, ROS distro, Gazebo version,
  ros_gz, OpenCV, GPU) and tell me if the pairing is consistent. Don't build
  yet."
- **Borrowing:** "Find a known-good example robot+camera for *my exact stack*,
  clone it, and get its camera into rqt_image_view unmodified. List the deps it
  needs first."
- **Building the robot:** "Build the URDF incrementally: chassis first, validate
  with check_urdf; then wheels; then preview in RViz; then add the drive plugin.
  Stop after each for me to inspect."
- **Textures/meshes:** "Use an absolute path for any texture/mesh referenced by
  a robot spawned from a string — relative paths won't resolve."
- **Perception:** "Check my OpenCV version FIRST and use the matching ArUco API.
  Write a node that just PRINTS the ID + distance before any motion."
- **Behavior:** "Write a proportional controller: spin to search, steer to
  center, drive forward, stop under a distance threshold. Keep all gains as named
  constants at the top so I can tune them."
- **When stuck:** paste the **full** error + the command above it. Say "teach me
  which command isolates this, then fix." Don't accept a silent fix.

Red flags to push back on: an answer that changes many files at once; uses
Gazebo **Classic** (`<gazebo>` Classic plugins, `gazebo11`); invents a topic
name instead of checking; or "fixes" something without telling you how it knew.

---

## 4. The 6 debug commands — symptom → reach for this
These are 90% of Gazebo/ROS debugging. Learn what each *tells* you.

| Command | What it tells you | Reach for it when |
|---|---|---|
| `gz topic -l` | which **Gazebo-side** channels exist | "is the sim even publishing this?" |
| `ros2 topic list` | which **ROS-side** topics exist | "did the bridge bring it across?" |
| `ros2 topic echo <t> --once` | the actual message content | "is the data sane / right type?" |
| `ros2 topic hz <t>` | the publish **rate** | "topic exists but is it *flowing*, and how fast?" |
| `rqt_image_view` | a camera topic, visually | "what does the robot actually see?" |
| `ros2 topic pub /cmd_vel …` | inject a command yourself | "does the robot move when *I* tell it to?" |

**Diagnosis ladder for "the camera/robot isn't working":**
1. `ros2 topic list` — does the topic exist at all? No → bridge/launch problem.
2. `ros2 topic hz <topic>` — is it flowing? No → sensor not rendering (is the
   world's Sensors system plugin present?) or sim is paused.
3. `rqt_image_view` — is the image sane (not black)? Black on a VM/WSL → OGRE2
   render trap; black on native → real bug.
4. `ros2 topic pub /cmd_vel …` — does the robot move? No → DiffDrive joints/topic
   wiring; yes but wrong way → axis/sign.

**Validate a robot before physics:** `check_urdf robot.urdf` (tree valid?) →
`display.launch.py` in RViz (geometry/joints look right? wheels spin about the
right axis?). Catch mistakes here — it's far cheaper than in the running sim.

---

## 5. Gotcha catalog (traps we actually hit — and the general lesson)
- **Version pairing.** Jazzy needs Harmonic; mixing is the #1 time sink.
- **Missing launch deps surface one at a time.** Read the **last** line of a
  launch error — it names the missing package. Install, repeat.
- **A collapsed launch:** find the **first** error and the process marked
  `was required`. Everything after is teardown noise.
- **"Failed to load a world"** = the world references models/textures it can't
  find (e.g. Fuel models not cached). Use a simpler world or fix the path.
- **Texture/mesh paths:** resolved **relative to the file they're written in**.
  A world is a file (relative paths OK); a robot spawned from a **string** has no
  folder — use **absolute** paths for its textures/meshes.
- **Primitive limits:** a cylinder wraps a texture around its rim (can't put an
  image on the flat face) → use a **UV-mapped mesh**. A box maps the texture onto
  each face (great for a marker cube).
- **A camera needs the world's Sensors system plugin** to render — the sensor
  alone produces nothing.
- **Segfault with no Python traceback** = a C-extension ABI mismatch, almost
  always **NumPy 1 vs 2**. Isolate (env var or venv) instead of forcing a
  system-wide change that could break your other projects.
- **OpenCV ArUco API forks at 4.7:** ≤4.6 uses `detectMarkers` +
  `estimatePoseSingleMarkers`; ≥4.7 uses the `ArucoDetector` class. Check your
  version first.
- **Distance needs the real marker size.** `estimatePoseSingleMarkers` takes the
  marker's true side length in metres; measure it (we measured the black border =
  0.888 of the cube face) or your distances are biased.

---

## 6. Resuming in a new session
The LLM forgets the conversation but re-reads your **standing-instructions file**
(your project rules + phase checklist) if your tool supports one. To pick up:
open the project folder and say
*"Read LEARNING_LOG.md and the checklist, tell me where we are, and continue."*
Keep `LEARNING_LOG.md` and `JARGON.md` updated after every phase — they are how
"future you" (and the LLM) recover context.
