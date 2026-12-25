area_dict = {
    "grid-25": (7800, 7800),
    "grid-64": (12900, 12900),
    "falcon": (6900, 6900),
    "hummingbird": (10800, 10800),
    "eagle": (15300, 15300),
    "Aspen-11": (9000, 9000),
    "Aspen-M": (12900, 12900),
    "xtree-53": (9300, 9300),
}


class QplacementDatabase:
    def __init__(self, chip_size_x=10000, chip_size_y=10000):
        self.chip_size_x = chip_size_x
        self.chip_size_y = chip_size_y

        self.c_graph = None
        self.c_graph_pos_map = {}

        # Component frequency mappings
        self.qubit_to_freq_map = {}
        self.edge_to_freq_map = {}
        self.wireblk_to_freq_map = {}
        self.poly_to_freq_map = {}

        # Component edge mappings
        self.wireblk_edge_map = {}
        self.poly_to_edge = {}
        self.wireblk_polygon_map = {}

        # Design geometry
        self.qubit_geo_data = {}
        self.path_geo_data = {}
        self.wireblk_def_data = {}

        # Pin distribution
        self.qubit_pin_distribution = {}
        self.pin_distribution = {}

        # Placement IO metadata
        self.lef_edge_macro_map = {}
        self.def_nodes_order = {}
        self.net_weight_list = []
        self.wireblk_in_group = []
        self.potential_collision_map = {}

    def __getstate__(self):
        state = self.__dict__.copy()
        state.pop("metal_design", None)
        state.pop("qubit_to_metal_map", None)
        return state


class FrequencyDatabase:
    def __init__(self, qubit_to_freq_map: dict, edge_to_freq_map: dict):
        self.qubit_to_freq_map = qubit_to_freq_map
        self.edge_to_freq_map = edge_to_freq_map
