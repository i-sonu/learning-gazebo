import os
from launch import LaunchDescription
from launch_ros.actions import Node

# Visualize robot.urdf in RViz with no physics:
#   robot_state_publisher  -> publishes /robot_description + TF for each link
#   joint_state_publisher_gui -> sliders to spin the wheel joints
#   rviz2 -> shows the model
URDF = os.path.join(os.path.dirname(__file__), 'robot.urdf')
RVIZ = os.path.join(os.path.dirname(__file__), 'urdf.rviz')


def generate_launch_description():
    with open(URDF, 'r') as f:
        robot_description = f.read()

    return LaunchDescription([
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            parameters=[{'robot_description': robot_description}],
        ),
        Node(
            package='joint_state_publisher_gui',
            executable='joint_state_publisher_gui',
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            arguments=['-d', RVIZ],
        ),
    ])
