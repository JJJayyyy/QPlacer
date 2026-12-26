# Auto-detect Linux + NVIDIA GPU vs macOS / CPU-only Linux
UNAME_S := $(shell uname -s)
HAS_NVIDIA := $(shell command -v nvidia-smi >/dev/null 2>&1 && echo 1 || echo 0)

ifeq ($(UNAME_S)-$(HAS_NVIDIA),Linux-1)
  DOCKERFILE ?= docker/Dockerfile.gpu
  IMAGE      ?= qplacer:cuda
  GPU_FLAGS  ?= --gpus 1
  DEVICE_ARG ?= --gpu
else
  DOCKERFILE ?= docker/Dockerfile.cpu
  IMAGE      ?= qplacer:cpu
  GPU_FLAGS  ?=
  DEVICE_ARG ?= --cpu
endif

TOPOLOGY ?= grid-25
RUN_ARGS ?= --compare-classical --eval --simulate

.PHONY: help setup docker docker-cpu docker-cuda build shell run test clean

help:
	@echo "QPlacer Docker Workflow (detected: $(IMAGE))"
	@echo "  make setup                     Build Docker image and compile C++ operators"
	@echo "  make docker                    Build Docker image ($(DOCKERFILE) -> $(IMAGE))"
	@echo "  make build                     Compile C++ operators inside container"
	@echo "  make shell                     Open an interactive container shell"
	@echo "  make run [TOPOLOGY=grid-25]    Run benchmark -> placement -> evaluation"
	@echo "  make test                      Run end-to-end smoke tests inside container"
	@echo "  make clean                     Remove build/ and compiled operators/"

setup: docker build

docker:
	docker build --file $(DOCKERFILE) --tag $(IMAGE) .

docker-cpu:
	docker build --file docker/Dockerfile.cpu --tag qplacer:cpu .

docker-cuda:
	docker build --file docker/Dockerfile.gpu --tag qplacer:cuda .

build:
	docker run --rm $(GPU_FLAGS) -v "$(CURDIR)":/Qplacer -w /Qplacer/qplacer $(IMAGE) ./compile.sh --clean

shell:
	docker run --rm -it $(GPU_FLAGS) -v "$(CURDIR)":/Qplacer -w /Qplacer/qplacer $(IMAGE) bash

run:
	docker run --rm $(GPU_FLAGS) -v "$(CURDIR)":/Qplacer -w /Qplacer/qplacer $(IMAGE) \
		python run_qplacer.py --topology $(TOPOLOGY) $(DEVICE_ARG) $(RUN_ARGS)

test:
	docker run --rm $(GPU_FLAGS) -v "$(CURDIR)":/Qplacer -w /Qplacer $(IMAGE) \
		python tests/test_smoke.py

clean:
	rm -rf build qplacer/operators
