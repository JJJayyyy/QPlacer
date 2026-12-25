from collections import defaultdict
import logging
import math
import string

import matplotlib.pyplot as plt
import numpy as np
from shapely.affinity import scale as shapely_scale, translate as shapely_translate
from shapely.geometry import LineString, Polygon

from qplacer_bm.utils import create_polygon


CONNECTION_FORMAT = 'rectangle'
LETTER_STRING = string.ascii_lowercase + string.digits

# Default TransmonPocket physical dimensions (in mm), matching Qiskit Metal's TransmonPocket
_TRANSMON_PAD_HEIGHT = 0.090
_TRANSMON_PAD_GAP = 0.030
_CONN_PAD_GAP = 0.050
_CONN_CPW_WIDTH = 0.010
_CONN_CPW_EXTEND = 0.000
_CONN_PAD_CPW_SHIFT = 0.005
_CONN_PAD_CPW_EXTENT = 0.025
_CONN_POCKET_RISE = 0.065
_CONN_POCKET_EXTENT = 0.005


class DesignFormator:
    def __init__(self, params, database):
        self.db = database
        self.params = params
        self.coresite_size_dict = {}
        self.wireblk_polygon_map = {}
        self.poly_cnt = 0

    def __call__(self, debugging=False):
        self.debugging = debugging
        self.scale_factor = self.params.scale_factor
        self.partition = self.params.partition
        self.qubit_size = self.params.qubit_size
        self.partition_size = self.params.partition_size
        self.padding_size = self.params.padding_size

        self.db.qubit_geo_data = self.create_qubit_geo_data()
        self.db.path_geo_data = {}
        self.db.qubit_pin_distribution = self.distribute_pins_equally()
        (
            self.db.wireblk_def_data,
            self.db.pin_distribution,
            self.db.poly_to_edge,
            self.db.poly_to_freq_map,
        ) = self.create_edges_def_data()
        self.db.wireblk_polygon_map = self.wireblk_polygon_map

    def create_qubit_geo_data(self):
        """Construct TransmonPocket qubit pocket and pin geometries directly with Shapely."""
        pad_width = round(self.params.qubit_pad_size * self.scale_factor) / self.scale_factor
        pocket_size = round(self.params.qubit_size * self.scale_factor) / self.scale_factor
        half_pocket = pocket_size / 2.0

        y_wire_start = _CONN_PAD_CPW_SHIFT + _CONN_CPW_WIDTH / 2.0
        y_wire_end = y_wire_start + _CONN_POCKET_RISE
        x_pocket_edge = (pocket_size - pad_width) / 2.0
        base_wire = LineString([
            (0.0, y_wire_start),
            (_CONN_PAD_CPW_EXTENT, y_wire_start),
            (x_pocket_edge - _CONN_POCKET_EXTENT, y_wire_end),
            (x_pocket_edge + _CONN_CPW_EXTEND, y_wire_end),
        ])
        y_pad_offset = _TRANSMON_PAD_HEIGHT + _TRANSMON_PAD_GAP / 2.0 + _CONN_PAD_GAP

        qubit_geo_data = {}
        for idx, (q_name, (x, y)) in enumerate(self.db.c_graph_pos_map.items(), start=1):
            cx = round(x * self.scale_factor) / self.scale_factor
            cy = round(y * self.scale_factor) / self.scale_factor
            pocket_poly = Polygon([
                (cx - half_pocket, cy - half_pocket),
                (cx + half_pocket, cy - half_pocket),
                (cx + half_pocket, cy + half_pocket),
                (cx - half_pocket, cy + half_pocket),
            ])

            pins = {}
            for pin_name, (loc_w, loc_h) in self.params.pin_to_loc.items():
                wire = shapely_scale(base_wire, xfact=float(loc_w), yfact=float(loc_h), origin=(0.0, 0.0))
                wire = shapely_translate(
                    wire,
                    xoff=cx + float(loc_w) * pad_width / 2.0,
                    yoff=cy + float(loc_h) * y_pad_offset,
                )
                pins[pin_name] = wire

            qubit_geo_data[q_name] = {'id': idx, 'geometry': pocket_poly, 'pins': pins}

        return qubit_geo_data

    def distribute_pins_equally(self):
        edges = list(self.db.c_graph.edges())
        node_pins = defaultdict(lambda: {'ne': 0, 'nw': 0, 'se': 0, 'sw': 0})
        pin_connections = defaultdict(list)

        def get_least_used_pin(node, pins_to_compare):
            filtered_pins = {pin: node_pins[node][pin] for pin in pins_to_compare}
            return min(filtered_pins, key=filtered_pins.get)

        for edge in edges:
            node_a, node_b = edge
            pos_a = self.db.c_graph_pos_map[node_a]
            pos_b = self.db.c_graph_pos_map[node_b]
            if pos_b[0] > pos_a[0] and pos_b[1] == pos_a[1]:
                pin_a = get_least_used_pin(node_a, ['ne', 'se'])
                pin_b = get_least_used_pin(node_b, ['nw', 'sw'])
            elif pos_b[0] < pos_a[0] and pos_b[1] == pos_a[1]:
                pin_a = get_least_used_pin(node_a, ['nw', 'sw'])
                pin_b = get_least_used_pin(node_b, ['ne', 'se'])
            elif pos_b[1] > pos_a[1] and pos_b[0] == pos_a[0]:
                pin_a = get_least_used_pin(node_a, ['ne', 'nw'])
                pin_b = get_least_used_pin(node_b, ['se', 'sw'])
            elif pos_b[1] < pos_a[1] and pos_b[0] == pos_a[0]:
                pin_a = get_least_used_pin(node_a, ['sw', 'se'])
                pin_b = get_least_used_pin(node_b, ['nw', 'ne'])
            elif pos_a[0] < pos_b[0] and pos_a[1] < pos_b[1]:
                pin_a, pin_b = 'ne', 'sw'
            elif pos_a[0] > pos_b[0] and pos_a[1] > pos_b[1]:
                pin_a, pin_b = 'sw', 'ne'
            elif pos_b[0] < pos_a[0] and pos_b[1] > pos_a[1]:
                pin_a, pin_b = 'nw', 'se'
            elif pos_b[0] > pos_a[0] and pos_b[1] < pos_a[1]:
                pin_a, pin_b = 'se', 'nw'
            else:
                raise ValueError("Undefined relative position between nodes")

            node_pins[node_a][pin_a] += 1
            node_pins[node_b][pin_b] += 1
            pin_connections[edge] = (pin_a, pin_b)

        return pin_connections

    def get_edge_wirelength(self, freq):
        # L = v_0 / (2 * f), with v_0 = 1.3e8 m/s
        if isinstance(freq, float):
            return 1.3e8 * 1000 / (2 * freq)
        elif isinstance(freq, str):
            return 65.0 / float(freq.lower().replace('ghz', '').strip())
        else:
            raise TypeError(f"Unsupported frequency type: {type(freq)}")

    def create_pos_matrix(self, p1, p2, width, rect_width, num_rect_w, num_poly):
        """Calculate the serpentine grid of wireblock positions between two endpoints."""
        def interpolate_points(start, end, num_points):
            return [
                (
                    start[0] + i * (end[0] - start[0]) / (num_points - 1),
                    start[1] + i * (end[1] - start[1]) / (num_points - 1),
                )
                for i in range(num_points)
            ]

        assert num_rect_w > 0 and num_poly > 0
        tmp_x1, tmp_y1 = p1
        tmp_x2, tmp_y2 = p2
        if tmp_y1 > tmp_y2 or tmp_x1 > tmp_x2:
            x1, y1 = p2
            x2, y2 = p1
        else:
            x1, y1 = p1
            x2, y2 = p2
        rect_l = math.ceil(num_poly / num_rect_w)
        matrix = np.empty((rect_l, num_rect_w), dtype=object)

        if rect_l > 1:
            angle = math.atan2(y2 - y1, x2 - x1)
            offset_x = math.sin(angle) * width / 2
            offset_y = math.cos(angle) * width / 2
            length = math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2) - rect_width

            corner0 = (x1 - offset_x, y1 + offset_y)
            corner1 = (x1 + offset_x, y1 - offset_y)
            corner2 = (corner1[0] + length * math.cos(angle), corner1[1] + length * math.sin(angle))
            corner3 = (corner0[0] + length * math.cos(angle), corner0[1] + length * math.sin(angle))
            rect_corners = [(round(x, 2), round(y, 2)) for x, y in [corner0, corner1, corner2, corner3]]
            if tmp_y1 > tmp_y2 or tmp_x1 > tmp_x2:
                top_edge = interpolate_points(rect_corners[0], rect_corners[1], num_rect_w + 1)
                bottom_edge = interpolate_points(rect_corners[3], rect_corners[2], num_rect_w + 1)
                left_edge = interpolate_points(top_edge[0], bottom_edge[0], rect_l)
                right_edge = interpolate_points(top_edge[-2], bottom_edge[-2], rect_l)
            else:
                top_edge = interpolate_points(rect_corners[0], rect_corners[1], num_rect_w + 1)
                bottom_edge = interpolate_points(rect_corners[3], rect_corners[2], num_rect_w + 1)
                left_edge = interpolate_points(top_edge[1], bottom_edge[1], rect_l)
                right_edge = interpolate_points(top_edge[-1], bottom_edge[-1], rect_l)

            for i in range(rect_l):
                matrix[i] = interpolate_points(left_edge[i], right_edge[i], num_rect_w)
        else:
            matrix[0] = [
                (x1 + (x2 - x1) * (i + 1) / (num_poly + 1), y1 + (y2 - y1) * (i + 1) / (num_poly + 1))
                for i in range(num_poly)
            ]

        connections_map = np.empty((rect_l, num_rect_w), dtype=object)
        for i in range(rect_l):
            if i % 2 == 0:
                for j in range(num_rect_w):
                    connections_map[i][j] = []
                    if j < num_rect_w - 1:
                        connections_map[i][j].append((i, j + 1))
                    if i < rect_l - 1:
                        connections_map[i][j].append((i + 1, j))
            else:
                for j in range(num_rect_w - 1, -1, -1):
                    connections_map[i][j] = []
                    if j > 0:
                        connections_map[i][j].append((i, j - 1))
                    if i < rect_l - 1:
                        connections_map[i][j].append((i + 1, j))

        idle_pts = rect_l * num_rect_w - num_poly
        first_row_idle = math.ceil(idle_pts / 2)
        last_row_idle = idle_pts - first_row_idle

        first_node_idx = first_row_idle
        last_node_idx = last_row_idle if (rect_l - 1) % 2 else num_rect_w - 1 - last_row_idle

        matrix[0, :first_node_idx] = None
        connections_map[0, :first_node_idx] = None
        if (rect_l - 1) % 2 == 0:
            matrix[rect_l - 1, last_node_idx + 1:] = None
            connections_map[rect_l - 1, last_node_idx + 1:] = None
        else:
            matrix[rect_l - 1, :last_node_idx] = None
            connections_map[rect_l - 1, :last_node_idx] = None

        m_nan_cnt = np.count_nonzero(matrix == None)
        cm_nan_cnt = np.count_nonzero(connections_map == None)
        assert m_nan_cnt == idle_pts and cm_nan_cnt == idle_pts, (
            f"Idle point mismatch: m_nan={m_nan_cnt}, cm_nan={cm_nan_cnt}, idle={idle_pts}"
        )

        if self.params.graph_debugging:
            fig, ax = plt.subplots()
            if rect_l > 1:
                for corner in rect_corners:
                    ax.plot(corner[0], corner[1], 'ro')
                rect_edges = np.array(rect_corners + [rect_corners[0]])
                ax.plot(rect_edges[:, 0], rect_edges[:, 1], 'r-')
            for row in matrix:
                for point in row:
                    if point is not None:
                        ax.plot(point[0], point[1], 'bx')
            ax.set_xlabel('X')
            ax.set_ylabel('Y')
            plt.close(fig)

        return matrix, connections_map, first_node_idx, last_node_idx

    def generate_unique_polygon_id(self, size=3):
        tmp_num = self.poly_cnt
        if tmp_num < 0:
            raise ValueError("Number must be non-negative")
        result = ''
        while tmp_num:
            tmp_num, rem = divmod(tmp_num, len(LETTER_STRING))
            result = LETTER_STRING[rem] + result
        result = result.rjust(size, LETTER_STRING[0])
        self.poly_cnt += 1
        return 'poly_' + result

    def create_edges_def_data(self):
        def get_closest_point(pos1, pos2, qubit_size, wireblk_size):
            def normalize(vector):
                norm = np.linalg.norm(vector)
                return vector / norm if norm else vector

            poly1 = create_polygon((qubit_size, qubit_size), pos1)
            poly2 = create_polygon((qubit_size, qubit_size), pos2)
            pt1 = (poly1.centroid.x, poly1.centroid.y)
            pt2 = (poly2.centroid.x, poly2.centroid.y)
            direct_v1 = np.array([pt2[0] - pt1[0], pt2[1] - pt1[1]])
            direct_v2 = np.array([pt1[0] - pt2[0], pt1[1] - pt2[1]])

            offset = 0.5 * (wireblk_size + qubit_size)
            return pt1 + normalize(direct_v1) * offset, pt2 + normalize(direct_v2) * offset

        new_pin_distribution = defaultdict(list)
        wireblk_def_data = {}
        poly_to_edge = {}
        poly_to_freq_map = {}
        logging.info(f'CONNECTION_FORMAT: {CONNECTION_FORMAT}')

        for edge, pins in self.db.qubit_pin_distribution.items():
            edge_freq = self.db.edge_to_freq_map[edge]
            edge_wirelength = self.get_edge_wirelength(edge_freq)
            node_a, node_b = edge
            pin_a, pin_b = pins
            pos_a, pos_b = self.db.c_graph_pos_map[node_a], self.db.c_graph_pos_map[node_b]

            if self.partition:
                num_poly = math.ceil(edge_wirelength * self.padding_size / (self.partition_size ** 2))
                wireblk_size = (self.partition_size, self.partition_size)
                assert num_poly != 0
                num_pt_width = math.floor(self.qubit_size / self.partition_size)

                m_pos_a, m_pos_b = get_closest_point(pos_a, pos_b, self.qubit_size, self.partition_size)
                if CONNECTION_FORMAT in ('rectangle', 'retangle'):
                    pos_matrix, connection_map, first_node_idx, last_node_idx = self.create_pos_matrix(
                        m_pos_a, m_pos_b, self.qubit_size, self.partition_size, num_pt_width, num_poly
                    )
                elif CONNECTION_FORMAT == 'line':
                    pos_matrix, connection_map, first_node_idx, last_node_idx = self.create_pos_matrix(
                        m_pos_a, m_pos_b, self.qubit_size, self.partition_size, num_poly, num_poly
                    )
                else:
                    raise ValueError(f"Unsupported CONNECTION_FORMAT: {CONNECTION_FORMAT}")

                logging.debug(
                    'pos_a: %s, pos_b: %s, partition: %s, num_poly: %d, edge_wl: %.2f, wireblk_size: %s',
                    pos_a, pos_b, self.partition, num_poly, edge_wirelength, wireblk_size,
                )

                wireblk_def_data[edge] = []
                poly_id_map = np.empty(pos_matrix.shape, dtype=object)
                half_w, half_h = wireblk_size[0] / 2.0, wireblk_size[1] / 2.0
                for r_idx, row in enumerate(pos_matrix):
                    for c_idx, point in enumerate(row):
                        if point is not None:
                            poly_id = self.generate_unique_polygon_id()
                            poly_id_map[r_idx][c_idx] = poly_id
                            die_polygon = Polygon([
                                (point[0] - half_w, point[1] - half_h),
                                (point[0] - half_w, point[1] + half_h),
                                (point[0] + half_w, point[1] + half_h),
                                (point[0] + half_w, point[1] - half_h),
                            ])
                            wireblk_def_data[edge].append((poly_id, die_polygon))
                            poly_to_edge[poly_id] = edge
                            poly_to_freq_map[poly_id] = edge_freq
                        else:
                            poly_id_map[r_idx][c_idx] = None

                first_node = poly_id_map[0][first_node_idx]
                new_pin_distribution[(node_a, first_node)] = (pin_a, 'IN')
                for r_idx, row in enumerate(connection_map):
                    for c_idx, connection in enumerate(row):
                        if connection is not None:
                            cur_node_id = poly_id_map[r_idx][c_idx]
                            for nr_idx, nc_idx in connection:
                                next_node_id = poly_id_map[nr_idx][nc_idx]
                                if cur_node_id is not None and next_node_id is not None:
                                    new_pin_distribution[(cur_node_id, next_node_id)] = ('OUT', 'IN')

                last_node = poly_id_map[-1][last_node_idx]
                new_pin_distribution[(last_node, node_b)] = ('OUT', pin_b)

                if "wireblk" not in self.coresite_size_dict:
                    self.coresite_size_dict["wireblk"] = self.partition_size
                if "wireblk" not in self.wireblk_polygon_map:
                    self.wireblk_polygon_map["wireblk"] = Polygon([
                        (0, 0),
                        (0, wireblk_size[1]),
                        (wireblk_size[0], wireblk_size[1]),
                        (wireblk_size[0], 0),
                    ])
            else:
                wireblk_size = (
                    round(self.partition_size * edge_wirelength / (self.qubit_size * 2), 2),
                    2 * (self.qubit_size * 2),
                )
                logging.debug(
                    'partition: %s, edge_wl: %.2f, wireblk_size: %s',
                    self.partition, edge_wirelength, wireblk_size,
                )
                midpoint = ((pos_a[0] + pos_b[0]) / 2, (pos_a[1] + pos_b[1]) / 2)
                half_w, half_h = wireblk_size[0] / 2, wireblk_size[1] / 2
                edge_polygon = Polygon([
                    (midpoint[0] - half_w, midpoint[1] - half_h),
                    (midpoint[0] - half_w, midpoint[1] + half_h),
                    (midpoint[0] + half_w, midpoint[1] + half_h),
                    (midpoint[0] + half_w, midpoint[1] - half_h),
                ])
                poly_id = self.generate_unique_polygon_id()
                wireblk_def_data[edge] = [(poly_id, edge_polygon)]
                poly_to_edge[poly_id] = edge
                poly_to_freq_map[poly_id] = edge_freq
                new_pin_distribution[(node_a, poly_id)] = (pin_a, "IN")
                new_pin_distribution[(poly_id, node_b)] = ("OUT", pin_b)
                self.coresite_size_dict[edge] = 2 * self.qubit_size
                self.wireblk_polygon_map[edge] = Polygon([
                    (0, 0),
                    (0, wireblk_size[1]),
                    (wireblk_size[0], wireblk_size[1]),
                    (wireblk_size[0], 0),
                ])

        return wireblk_def_data, new_pin_distribution, poly_to_edge, poly_to_freq_map
