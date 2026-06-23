import os
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, SetEnvironmentVariable
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare

# Paths derived from this file's location
HERE = os.path.dirname(__file__)                       # .../learning-gazebo/robot
ROOT = os.path.dirname(HERE)                            # .../learning-gazebo
URDF = os.path.join(HERE, 'robot.urdf')
WORLD = os.path.join(ROOT, 'worlds', 'room.sdf')
WORLDS_DIR = os.path.join(ROOT, 'worlds')              # so the floor texture resolves


def generate_launch_description():
    with open(URDF, 'r') as f:
        robot_description = f.read()

    pkg_ros_gz_sim = FindPackageShare('ros_gz_sim')

    # Let Gazebo find materials/textures/checkerboard.png referenced in room.sdf
    set_resource_path = SetEnvironmentVariable('GZ_SIM_RESOURCE_PATH', WORLDS_DIR)

    # Start Gazebo with our world, already running ("-r")
    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            [pkg_ros_gz_sim, '/launch/gz_sim.launch.py']),
        launch_arguments={'gz_args': f'{WORLD} -r'}.items(),
    )

    # Publish the URDF on /robot_description (+ base->wheel TF from joint_states)
    rsp = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        parameters=[{'robot_description': robot_description,
                     'use_sim_time': True}],
    )

    # Inject the robot into the running world; z=0.1 so wheels settle onto floor
    spawn = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=['-topic', 'robot_description', '-name', 'my_bot', '-z', '0.1'],
        output='screen',
    )

    # Wire ROS <-> Gazebo topics
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
            '/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist',
            '/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry',
            '/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model',
            '/tf@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V',
            '/camera/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo',
        ],
        output='screen',
    )

    # Dedicated bridge for the image stream (handles encoding properly)
    image_bridge = Node(
        package='ros_gz_image',
        executable='image_bridge',
        arguments=['/camera/image'],
        output='screen',
    )

    return LaunchDescription([set_resource_path, gazebo, rsp, spawn, bridge,
                              image_bridge])
