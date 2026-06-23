#!/usr/bin/env python3
"""Search -> center -> approach -> hit, with simple proportional control.

Detect the ArUco marker; if none seen recently, spin to search; when seen,
turn to centre it (P-control on lateral offset) and drive forward (P-control
on distance); when distance < HIT_DIST, stop and declare a hit.
"""
import numpy as np
import cv2
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image, CameraInfo
from geometry_msgs.msg import Twist
from cv_bridge import CvBridge
from rclpy.duration import Duration

MARKER_LENGTH = 0.178      # outer black border side, metres

# --- tuning knobs ---
SEARCH_WZ     = 0.5        # spin speed while searching (rad/s)
KP_ANG        = 2.0        # steering gain (rad/s per metre of lateral offset)
FORWARD_SPEED = 0.3        # constant forward speed while approaching (m/s)
MAX_WZ        = 1.0        # cap angular speed
CENTER_TOL    = 0.10       # |lateral| below this => allowed to drive forward
HIT_DIST      = 0.20       # start the blind lunge below this distance (m)
LUNGE_TIME    = 5.0        # s of blind forward push after reaching HIT_DIST
LOST_TIMEOUT  = 0.5        # s without a detection => go back to searching


class ArucoChase(Node):
    def __init__(self):
        super().__init__('aruco_chase')
        self.bridge = CvBridge()
        self.K = None
        self.D = None
        self.last_seen = None      # ros time of last detection
        self.lunge_until = None    # ros time to stop the blind forward push
        self.done = False

        self.dictionary = cv2.aruco.getPredefinedDictionary(
            cv2.aruco.DICT_ARUCO_ORIGINAL)
        self.params = cv2.aruco.DetectorParameters_create()

        self.pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.create_subscription(CameraInfo, '/camera/camera_info',
                                 self.on_info, 10)
        self.create_subscription(Image, '/camera/image', self.on_image, 10)
        self.get_logger().info('aruco_chase started')

    def on_info(self, msg):
        self.K = np.array(msg.k, dtype=np.float64).reshape(3, 3)
        self.D = np.array(msg.d, dtype=np.float64)

    def send(self, vx, wz):
        t = Twist()
        t.linear.x = float(vx)
        t.angular.z = float(wz)
        self.pub.publish(t)

    def on_image(self, msg):
        now = self.get_clock().now()

        # Blind lunge: ignore vision, push forward for LUNGE_TIME, then stop.
        if self.lunge_until is not None:
            if now < self.lunge_until:
                self.send(FORWARD_SPEED, 0.0)
            elif not self.done:
                self.done = True
                self.send(0.0, 0.0)
                self.get_logger().info('collision successful')
            else:
                self.send(0.0, 0.0)
            return

        frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        corners, ids, _ = cv2.aruco.detectMarkers(
            gray, self.dictionary, parameters=self.params)

        seen = ids is not None and self.K is not None
        if seen:
            self.last_seen = now
            rvecs, tvecs, _ = cv2.aruco.estimatePoseSingleMarkers(
                corners, MARKER_LENGTH, self.K, self.D)
            t = tvecs[0][0]
            lateral = float(t[0])           # +x = marker to the right
            dist = float(np.linalg.norm(t))

            if dist < HIT_DIST:
                self.lunge_until = now + Duration(seconds=LUNGE_TIME)
                self.send(FORWARD_SPEED, 0.0)
                self.get_logger().info('reached %.2f m -> lunging forward %.0f s'
                                       % (dist, LUNGE_TIME))
                return

            wz = float(np.clip(-KP_ANG * lateral, -MAX_WZ, MAX_WZ))
            vx = FORWARD_SPEED if abs(lateral) < CENTER_TOL else 0.0
            self.send(vx, wz)
            self.get_logger().info('chase: dist=%.2f lat=%+.2f vx=%.2f wz=%+.2f'
                                   % (dist, lateral, vx, wz),
                                   throttle_duration_sec=0.3)
            return

        # not seen now -> search if lost long enough
        lost = (self.last_seen is None or
                (now - self.last_seen).nanoseconds * 1e-9 > LOST_TIMEOUT)
        if lost:
            self.send(0.0, SEARCH_WZ)
            self.get_logger().info('search...', throttle_duration_sec=1.0)


def main():
    rclpy.init()
    node = ArucoChase()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.send(0.0, 0.0)
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
