import logging

from shapely.affinity import translate
from shapely.geometry import MultiPolygon, Polygon


class LefFileWriter:
    def __init__(self, params):
        self.microns = params.scale_factor
        self.partition = params.partition
        self.coresite_size = params.partition_size if self.partition else params.qubit_size
        self.edge_macro_map = {}

    def __call__(self, file_path, db, debugging=False):
        qubit_lef_data = next(iter(db.qubit_geo_data.values()))
        wire_lef_data = db.wireblk_polygon_map
        lef_str = self.lef_header(size_x=self.coresite_size, size_y=self.coresite_size)
        lef_str += self.format_qubit_to_lef('QUBIT', qubit_lef_data)
        lef_str += self.format_wireblk_to_lef(wire_lef_data)
        lef_str += self.lef_footer()
        with open(file_path, 'w') as file:
            file.write(lef_str)
            logging.info(f"Content written to {file_path}")
        return self.edge_macro_map

    def format_qubit_to_lef(self, name, qubit_data, buffer_width=0.01):
        org_qubit_geo: Polygon = qubit_data["geometry"]
        org_q_minx, org_q_miny, _, _ = org_qubit_geo.bounds
        qubit_geo = translate(org_qubit_geo, xoff=-org_q_minx, yoff=-org_q_miny)
        q_minx, q_miny, q_maxx, q_maxy = qubit_geo.bounds

        lef_str = f"MACRO {name}\n"
        lef_str += "    CLASS CORE ;\n"
        lef_str += f"    FOREIGN {name} 0.000000 0.000000 ;\n"
        lef_str += "    ORIGIN 0.000000 0.000000 ;\n"
        lef_str += f"    SIZE {(q_maxx - q_minx):.6f} BY {(q_maxy - q_miny):.6f} ;\n"
        lef_str += "    SYMMETRY X Y ;\n"

        for pin_name, org_pin_geo in qubit_data['pins'].items():
            pin_geo = translate(org_pin_geo, xoff=-org_q_minx, yoff=-org_q_miny)
            pin_geo_poly = pin_geo.buffer(buffer_width).intersection(qubit_geo)
            unioned_poly = pin_geo_poly.convex_hull if isinstance(pin_geo_poly, MultiPolygon) else pin_geo_poly
            p_minx, p_miny, p_maxx, p_maxy = unioned_poly.bounds

            lef_str += f"    PIN {pin_name}\n"
            lef_str += "        DIRECTION INPUT ;\n"
            lef_str += "        USE SIGNAL ;\n"
            lef_str += "        PORT\n"
            lef_str += "        LAYER Metal1 ;\n"
            lef_str += (
                f"        RECT {(p_minx - q_minx):.6f} {(p_miny - q_miny):.6f} "
                f"{(p_maxx - q_minx):.6f} {(p_maxy - q_miny):.6f} ;\n"
            )
            lef_str += "        END\n"
            lef_str += f"    END {pin_name}\n"

        lef_str += f"END {name}\n\n"
        return lef_str

    def _format_wireblk_macro(self, macro_name, org_wireblk_geo):
        org_minx, org_miny, _, _ = org_wireblk_geo.bounds
        wireblk_geo = translate(org_wireblk_geo, xoff=-org_minx, yoff=-org_miny)
        minx, miny, maxx, maxy = wireblk_geo.bounds

        width, height = maxx - minx, maxy - miny
        p_width, p_height = width / 10.0, height / 10.0
        in_p_x, in_p_y = minx, miny + p_height
        out_p_x, out_p_y = width - p_width, height - p_height * 2
        pin_geo = {
            'IN': Polygon([
                (in_p_x, in_p_y),
                (in_p_x + p_width, in_p_y),
                (in_p_x + p_width, in_p_y + p_height),
                (in_p_x, in_p_y + p_height),
            ]),
            'OUT': Polygon([
                (out_p_x, out_p_y),
                (out_p_x + p_width, out_p_y),
                (out_p_x + p_width, out_p_y + p_height),
                (out_p_x, out_p_y + p_height),
            ]),
        }

        lef_str = f"MACRO {macro_name}\n"
        lef_str += "    CLASS CORE ;\n"
        lef_str += f"    FOREIGN {macro_name} 0.000000 0.000000 ;\n"
        lef_str += "    ORIGIN 0.000000 0.000000 ;\n"
        lef_str += f"    SIZE {round(width, 3):.6f} BY {round(height, 3):.6f} ;\n"
        lef_str += "    SYMMETRY X Y ;\n"
        lef_str += "    SITE CoreSite ;\n"

        for pin_name, geo in pin_geo.items():
            p_minx, p_miny, p_maxx, p_maxy = geo.bounds
            lef_str += f"    PIN {pin_name}\n"
            lef_str += f"        DIRECTION {pin_name}PUT ;\n"
            lef_str += "        USE SIGNAL ;\n"
            lef_str += "        PORT\n"
            lef_str += "        LAYER Metal1 ;\n"
            lef_str += f"        RECT {p_minx:.6f} {p_miny:.6f} {p_maxx:.6f} {p_maxy:.6f} ;\n"
            lef_str += "        END\n"
            lef_str += f"    END {pin_name}\n"

        lef_str += f"END {macro_name}\n\n"
        return lef_str

    def format_wireblk_to_lef(self, wireblk_polygon_dict, name='WIRE_BLK'):
        if self.partition:
            self.edge_macro_map["wireblk"] = name
            return self._format_wireblk_macro(name, wireblk_polygon_dict["wireblk"])

        lef_parts = []
        for edge, wireblk_geo in wireblk_polygon_dict.items():
            macro_name = f"{name}_{'_'.join(edge)}"
            self.edge_macro_map[edge] = macro_name
            lef_parts.append(self._format_wireblk_macro(macro_name, wireblk_geo))
        return "".join(lef_parts)

    def lef_header(self, size_x=0.2, size_y=0.2):
        lef_str = 'VERSION 5.8 ;\n\nBUSBITCHARS "[]" ;\n\nDIVIDERCHAR "/" ;\n\n'
        lef_str += f"UNITS\n    DATABASE MICRONS {self.microns} ;\nEND UNITS\n\n"
        lef_str += "MANUFACTURINGGRID 0.000500 ;\n\nCLEARANCEMEASURE EUCLIDEAN ;\nUSEMINSPACING OBS ON ;\n\n"
        lef_str += f"SITE CoreSite\n    CLASS CORE ;\n    SIZE {size_x:.3f} BY {size_y:.3f} ;\nEND CoreSite\n\n"
        return lef_str

    def lef_footer(self):
        return "END LIBRARY\n"
