#!/usr/bin/env python3
"""Subscribe to the camera, detect ArUco marker(s), print ID + distance.

OpenCV here is 4.6 (system), so we use the LEGACY ArUco API:
  getPredefinedDictionary + DetectorParameters_create + detectMarkers
  + estimatePoseSingleMarkers
(4.7+ would use cv2.aruco.ArucoDetector instead.)
"""
import numpy as np
import cv2
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import Image, CameraInfo
from cv_bridge import CvBridge

# Outer side length of the black marker border in metres.
# Measured from the PNG: black square = 0.888 of the 0.2 m cube face.
MARKER_LENGTH = 0.178


class ArucoDetect(Node):
    def __init__(self):
        super().__init__('aruco_detect')
        self.bridge = CvBridge()
        self.K = None          # 3x3 camera matrix (from camera_info)
        self.D = None          # distortion coefficients

        self.dictionary = cv2.aruco.getPredefinedDictionary(
            cv2.aruco.DICT_ARUCO_ORIGINAL)
        self.params = cv2.aruco.DetectorParameters_create()

        self.create_subscription(CameraInfo, '/camera/camera_info',
                                 self.on_info, 10)
        self.create_subscription(Image, '/camera/image', self.on_image, 10)
        self.get_logger().info('aruco_detect started, waiting for images...')

    def on_info(self, msg: CameraInfo):
        self.K = np.array(msg.k, dtype=np.float64).reshape(3, 3)
        self.D = np.array(msg.d, dtype=np.float64)

    def on_image(self, msg: Image):
        frame = self.bridge.imgmsg_to_cv2(msg, desired_encoding='bgr8')
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        corners, ids, _ = cv2.aruco.detectMarkers(
            gray, self.dictionary, parameters=self.params)

        if ids is None:
            self.get_logger().info('no marker', throttle_duration_sec=2.0)
            return

        if self.K is None:
            self.get_logger().info('marker(s) %s seen, waiting camera_info...'
                                   % ids.ravel().tolist(),
                                   throttle_duration_sec=1.0)
            return

        rvecs, tvecs, _ = cv2.aruco.estimatePoseSingleMarkers(
            corners, MARKER_LENGTH, self.K, self.D)
        for i, mid in enumerate(ids.ravel()):
            t = tvecs[i][0]
            dist = float(np.linalg.norm(t))
            self.get_logger().info(
                'id=%d  dist=%.2f m  (x=%.2f y=%.2f z=%.2f)'
                % (mid, dist, t[0], t[1], t[2]),
                throttle_duration_sec=0.3)


def main():
    rclpy.init()
    node = ArucoDetect()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
