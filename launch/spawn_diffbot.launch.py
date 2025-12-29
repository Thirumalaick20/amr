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

    # ---------------- Paths ----------------
    xacro_file = os.path.join(pkg_my_robot, 'urdf', 'my_diff_bot.urdf.xacro')
    world_file = os.path.join(pkg_my_robot, 'worlds', 'empty.sdf')
    controllers_file = os.path.join(pkg_my_robot, 'config', 'diffbot_controllers.yaml')
    rviz_config = os.path.join(pkg_my_robot, 'config', 'my_diff_bot.rviz')

    use_sim_time = LaunchConfiguration('use_sim_time', default='true')

    # ---------------- Static TF Fix ----------------
    static_tf_fix_node = Node(
        package='tf2_ros',
        executable='static_transform_publisher',
        name='lidar_frame_fixer',
        arguments=[
            '0', '0', '0',
            '0', '0', '0',
            'lidar_link',
            'my_diff_bot/base_link/lidar_sensor'
        ],
        parameters=[{'use_sim_time': use_sim_time}],
        output='screen'
    )

    # ---------------- Gazebo ----------------
    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(
                get_package_share_directory('ros_gz_sim'),
                'launch',
                'gz_sim.launch.py'
            )
        ),
        launch_arguments={'gz_args': f'-r {world_file}'}.items()
    )

    # ---------------- Robot State Publisher ----------------
    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        parameters=[{
            'robot_description': ParameterValue(
                Command(['xacro ', xacro_file]),
                value_type=str
            ),
            'use_sim_time': use_sim_time
        }],
        output='screen'
    )

    # ---------------- ros2_control ----------------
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

    # ---------------- Spawn Robot ----------------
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

    # ---------------- Controllers ----------------
    joint_state_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['joint_state_broadcaster'],
        output='screen'
    )

    diff_drive_spawner = Node(
        package='controller_manager',
        executable='spawner',
        arguments=['diff_drive_controller'],
        output='screen'
    )

    # ---------------- ROS ↔ Gazebo Bridge (EXACT COMMAND YOU GAVE) ----------------
    bridge_node = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/cmd_vel@geometry_msgs/msg/Twist@gz.msgs.Twist',
            '/odom@nav_msgs/msg/Odometry@gz.msgs.Odometry',
            '/joint_states@sensor_msgs/msg/JointState@gz.msgs.Model',
            '/scan@sensor_msgs/msg/LaserScan@gz.msgs.LaserScan',
            '/tf@tf2_msgs/msg/TFMessage@gz.msgs.Pose_V'
        ],
        output='screen'
    )

    # ---------------- RViz ----------------
    rviz_node = Node(
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        arguments=['-d', rviz_config],
        parameters=[{'use_sim_time': use_sim_time}],
        output='screen'
    )

    # ---------------- Launch ----------------
    return LaunchDescription([
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='true',
            description='Use simulation clock'
        ),

        gz_sim,
        robot_state_publisher,
        ros2_control_node,
        spawn_robot,

        joint_state_spawner,
        diff_drive_spawner,

        bridge_node,
        static_tf_fix_node,
        rviz_node
    ])
