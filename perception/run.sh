#!/usr/bin/env bash
# Run a perception node with ~/.local hidden (PYTHONNOUSERSITE=1) so ROS uses
# the system NumPy 1.26 + cv2 4.6 it was built against (no segfault).
export PYTHONNOUSERSITE=1
source /opt/ros/jazzy/setup.bash
# Usage: run.sh [node_file.py]   (default: aruco_detect.py)
exec python3 "$(dirname "$0")/${1:-aruco_detect.py}" "${@:2}"
