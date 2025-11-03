from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.substitutions import Command, LaunchConfiguration
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from ament_index_python.packages import get_package_share_directory
import os


def generate_launch_description():
    pkg_my_robot = get_package_share_directory('my_diff_bot')

    # File paths
    xacro_file = os.path.join(pkg_my_robot, 'urdf', 'my_diff_bot.urdf.xacro')
    world_file = os.path.join(pkg_my_robot, 'worlds', 'empty.sdf')
    controllers_file = os.path.join(pkg_my_robot, 'config', 'diffbot_controllers.yaml')
    bridge_file = os.path.join(pkg_my_robot, 'config', 'bridge.yaml')  # ✅ add bridge config

    # Launch argument
    use_sim_time = LaunchConfiguration('use_sim_time', default='true')

    # --- Static transform publisher (lidar frame fix) ---
    static_tf_fix_node = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        name='lidar_frame_fixer',
        output='screen',
        arguments=[
            '0', '0', '0',          # translation (x, y, z)
            '0', '0', '0',          # rotation (roll, pitch, yaw)
            'lidar_link',           # parent
            'my_diff_bot/base_link/lidar_sensor'  # child
        ],
        parameters=[{'use_sim_time': use_sim_time}]
    )

    # --- ROS-Gazebo Bridge ---
    bridge_node = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='ros_gz_bridge',
        output='screen',
        parameters=[bridge_file],  # ✅ Correct way to pass the YAML file
        arguments=['--ros-args'],
    )

    # --- Robot State Publisher ---
    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': ParameterValue(Command(['xacro ', xacro_file]), value_type=str),
            'use_sim_time': use_sim_time
        }]
    )

    # --- ROS2 Control Node ---
    ros2_control_node = Node(
        package='controller_manager',
        executable='ros2_control_node',
        parameters=[
            {'robot_description': ParameterValue(Command(['xacro ', xacro_file]), value_type=str)},
            controllers_file,
            {'use_sim_time': use_sim_time}
        ],
        output='screen'
    )

    # --- Ignition Gazebo Simulation ---
    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(get_package_share_directory('ros_gz_sim'), 'launch', 'gz_sim.launch.py')
        ),
        launch_arguments={'gz_args': f'-r {world_file}'}.items()
    )

    # --- Spawn Robot ---
    spawn_robot = Node(
        package='ros_ign_gazebo',
        executable='create',
        arguments=[
            '-topic', '/robot_description',
            '-name', 'my_diff_bot',
            '-allow_renaming', 'true',
            '-x', '1.0',
            '-y', '1.0',
            '-z', '0.05'
        ],
        output='screen'
    )

    # --- Controller Spawners ---
    joint_state_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['joint_state_broadcaster', '--controller-manager', '/controller_manager'],
        output='screen'
    )

    diff_drive_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['diff_drive_controller', '--controller-manager', '/controller_manager'],
        output='screen'
    )

    # --- Final Launch Description ---
    return LaunchDescription([
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='true',
            description='Use simulation (Gazebo) clock if true'
        ),
        gz_sim,
        robot_state_publisher,
        ros2_control_node,
        spawn_robot,
        joint_state_spawner,
        diff_drive_spawner,
        bridge_node,         # ✅ Added bridge node here
        static_tf_fix_node   # ✅ Your TF correction
    ])
