# CUDA-enabled image for Linux servers with NVIDIA GPUs
FROM pytorch/pytorch:2.2.2-cuda11.8-cudnn8-devel

ENV DEBIAN_FRONTEND=noninteractive
ENV QISKIT_METAL_HEADLESS=1
ENV QT_QPA_PLATFORM=offscreen

# Install system build and runtime dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        cmake \
        bison \
        flex \
        libfl-dev \
        git \
        pkg-config \
        zlib1g-dev \
        libcairo2-dev \
        libboost-all-dev \
        libkrb5-dev \
        libgl1 \
        libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Create conda environment matching QPlacer Python dependencies
RUN conda create -y --name qplacer_env python=3.9 pip "geopandas=0.14.4" "shapely<2" -c conda-forge \
    && conda clean -afy \
    && conda init bash

ENV CONDA_DEFAULT_ENV=qplacer_env
ENV PATH=/opt/conda/envs/qplacer_env/bin:$PATH

# Install PyTorch matching the container's CUDA 11.8 toolkit, then remaining requirements
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir torch==2.2.2 --index-url https://download.pytorch.org/whl/cu118 \
    && pip install --no-cache-dir -r /tmp/requirements.txt \
    && rm -f /tmp/requirements.txt

WORKDIR /Qplacer
