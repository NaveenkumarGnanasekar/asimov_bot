import math
import rclpy
from rclpy.node import Node
from rclpy.signals import SignalHandlerOptions
from rclpy.qos import qos_profile_sensor_data
from geometry_msgs.msg import Twist
from sensor_msgs.msg import LaserScan

SPEED = 0.3        # m/s
START_R = 1.0      # m
MAX_R = 4.0        # m
STEP = 0.25        # m
CLEARANCE = 0.45   # half robot width + margin
LOOKAHEAD = 1.2    # m along the path
LIDAR_X = 0.242    # lidar offset from robot centre


class CirclePolicy(Node):
    def __init__(self):
        super().__init__('circle_policy')
        self.radius = START_R
        self.pub = self.create_publisher(Twist, '/cmd_vel', 10)
        self.create_subscription(
            LaserScan, '/scan', self.on_scan, qos_profile_sensor_data)

    def blocked(self, points, r):
        for x, y in points:
            on_path = abs(math.hypot(x, y - r) - r) < CLEARANCE
            ahead = math.atan2(x, r - y) % (2 * math.pi)
            if on_path and r * ahead < LOOKAHEAD:
                return True
        return False

    def on_scan(self, scan):
        points = []
        for i, d in enumerate(scan.ranges):
            if not scan.range_min < d < scan.range_max:
                continue
            a = scan.angle_min + i * scan.angle_increment
            x, y = LIDAR_X + d * math.cos(a), d * math.sin(a)
            if abs(x) > 0.31 or abs(y) > 0.31:   # ignore the robot itself
                points.append((x, y))

        cmd = Twist()
        r = self.radius
        while r <= MAX_R and self.blocked(points, r):
            r += STEP

        if r <= MAX_R:
            if r != self.radius:
                self.get_logger().info(f'Obstacle: radius now {r:.2f} m')
            self.radius = r
            cmd.linear.x = SPEED
            cmd.angular.z = SPEED / r
        else:
            cmd.angular.z = 0.5   # no larger circle is clear, so turn in place
        self.pub.publish(cmd)


def main():
    rclpy.init(signal_handler_options=SignalHandlerOptions.NO)
    node = CirclePolicy()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        node.pub.publish(Twist())   # stop the robot
    node.destroy_node()
    rclpy.shutdown()


if __name__ == '__main__':
    main()