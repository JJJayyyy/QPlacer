import os
import sys
import time
import logging
import matplotlib
matplotlib.use('Agg')
import numpy as np
import torch

root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if root_dir not in sys.path:
    sys.path.append(root_dir)
operator_module_path = f'{root_dir}/operators'
if operator_module_path not in sys.path:
    sys.path.append(operator_module_path)

from Params import Params
from PlaceDB import PlaceDB
from NonLinearPlace import NonLinearPlace
import operators.qplacement.configure as configure


def place(params):
    """
    Top API to run the entire placement flow.

    Args:
        - params (Params): Placement parameters
    """
    cuda_compiled = configure.compile_configurations["CUDA_FOUND"] == 'TRUE'
    if params.gpu and (not cuda_compiled or not torch.cuda.is_available()):
        logging.warning(
            "GPU requested (gpu=1), but CUDA is %s. Falling back to CPU mode.",
            "not compiled" if not cuda_compiled else "not available on this machine",
        )
        params.gpu = 0
    np.random.seed(params.random_seed)

    tt = time.time()
    placedb = PlaceDB()
    placedb(params)
    logging.info("reading database takes %.4f seconds" % (time.time() - tt))

    tt = time.time()
    placer = NonLinearPlace(params, placedb)
    logging.info("placement initialization takes %.4f seconds" % (time.time() - tt))
    placer(params, placedb)
    logging.info("placement takes %.4f seconds" % (time.time() - tt))



if __name__ == "__main__":
    logging.root.name = 'QPlacer'
    logging.basicConfig(level=logging.INFO,
                        format='[%(levelname)-7s] %(name)s - %(message)s',
                        stream=sys.stdout)
    params = Params()
    params.printWelcome()

    args = sys.argv[1:]
    force_cpu = False
    disable_dp = False
    if '--cpu' in args:
        force_cpu = True
        args = [a for a in args if a != '--cpu']
    if '--no-dp' in args:
        disable_dp = True
        args = [a for a in args if a != '--no-dp']

    if len(args) == 0 or '-h' in args or '--help' in args:
        params.printHelp()
        exit()
    elif len(args) != 1:
        logging.error("Input parameters is required in json format")
        params.printHelp()
        exit()

    params.load(args[0])
    if force_cpu:
        params.gpu = 0
    if disable_dp:
        params.frequency_dp_flag = 0
    os.environ["OMP_NUM_THREADS"] = "%d" % (params.num_threads)

    tt = time.time()
    place(params)
