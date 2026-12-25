import copy
import json
import logging
import os
import pickle

from qplacer_bm.qplacement_database import FrequencyDatabase, QplacementDatabase
from qplacer_bm.qplacement_param import QplacementParam


data_template = {
    "lef_input": [],
    "def_input": "",
    "gpu": 0,
    "num_bins_x": 512,
    "num_bins_y": 512,
    "global_place_stages": [
        {
            "num_bins_x": 512,
            "num_bins_y": 512,
            "iteration": 1000,
            "learning_rate": 0.01,
            "wirelength": "weighted_average",
            "optimizer": "nesterov",
        }
    ],
    "target_density": 1.0,
    "density_weight": 8e-4,
    "gamma": 4.0,
    "random_seed": 100,
    "ignore_net_degree": 100,
    "enable_fillers": 1,
    "gp_noise_ratio": 0.025,
    "random_center_init_flag": 0,
    "global_place_flag": 1,
    "legalize_flag": 1,
    "qplacer_legalize_flag": 0,
    "stop_overflow": 0.1,
    "dtype": "float32",
    "plot_flag": 1,
    "sort_nets_by_degree": 0,
    "num_threads": 8,
    "deterministic_flag": 0,
    "frequency_assign": 1,
    "frequency_density_weight": [],
}


class JsonFileWriter:
    def __init__(self, params: QplacementParam):
        self.data = copy.deepcopy(data_template)
        self.params = params
        self.data['qubit_dist_threhold'] = params.q_th * params.scale_factor
        self.data['coupler_dist_threhold'] = params.res_th * params.scale_factor

    def __call__(self, db: QplacementDatabase, save_freq=True):
        assert len(db.potential_collision_map) > 0, "potential_collision_map is empty"
        file_name = self.params.file_name
        json_dir = self.params.file_paths["json_dir"]
        os.makedirs(json_dir, exist_ok=True)

        self.data["lef_input"] = [self.params.file_paths['lef']]
        self.data["def_input"] = self.params.file_paths['def']
        self.data["num_qubit"] = len(db.qubit_to_freq_map)
        self.data["num_coupler"] = len(db.poly_to_freq_map)
        self.data["density_weight"] = self.params.density_weight

        if self.params.freq_assign:
            self.data["net_weight_list"] = db.net_weight_list
            assert len(db.wireblk_in_group) > 0
            self.data["wireblk_in_group"] = db.wireblk_in_group
            self.data["potential_collision_map"] = db.potential_collision_map
            self.data["frequency_density_weight"] = self.params.frequency_density_weight
            self.data["random_center_init_flag"] = self.params.random_center_init_flag
            self.data["global_place_flag"] = 1
            self.data["legalize_flag"] = 1
            self.data["qplacer_legalize_flag"] = 1
        elif "legal" in self.params.file_name:
            logging.info("Classical placer with QPlacer legalization")
            self.data["frequency_density_weight"] = 0
            self.data["frequency_assign"] = 0
            self.data["random_center_init_flag"] = self.params.random_center_init_flag
            self.data["qplacer_legalize_flag"] = 1
            self.data["wireblk_in_group"] = db.wireblk_in_group
        else:
            self.data["frequency_density_weight"] = 0
            self.data["frequency_assign"] = 0
            self.data["random_center_init_flag"] = self.params.random_center_init_flag
            self.data["qplacer_legalize_flag"] = 0

        json_filename = os.path.join(json_dir, f'{file_name}.json')
        with open(json_filename, 'w') as f:
            json.dump(self.data, f, indent=4)
            logging.info(f"Content written to {json_filename}")

        params_path = os.path.join(json_dir, f'{file_name}_params.pkl')
        with open(params_path, 'wb') as file:
            pickle.dump(self.params, file)
            logging.info(f"Save params to {params_path}")

        db_path = os.path.join(json_dir, f'{file_name}_db.pkl')
        with open(db_path, 'wb') as file:
            pickle.dump(db, file)
            logging.info(f"Save data to {db_path}")

        if save_freq:
            freq_dir = self.params.file_paths["freq"]
            freq_db = FrequencyDatabase(db.qubit_to_freq_map, db.edge_to_freq_map)
            with open(freq_dir, 'wb') as file:
                pickle.dump(freq_db, file)
                logging.info(f"Save freqdb to {freq_dir}")
