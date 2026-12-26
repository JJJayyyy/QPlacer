set(OP_NAME frequency_repulsion)

set(TARGET_NAME ${OP_NAME})
set(INCLUDE_DIRS ${CMAKE_CURRENT_SOURCE_DIR}/..)
set(LINK_LIBS qplacer_utility_cxx OpenMP::OpenMP_CXX)

add_pytorch_extension(${TARGET_NAME}_cpp 
  src/frequency_repulsion.cpp
  EXTRA_INCLUDE_DIRS ${INCLUDE_DIRS}
  EXTRA_LINK_LIBRARIES ${LINK_LIBS})

install(TARGETS 
  ${TARGET_NAME}_cpp 
  DESTINATION qplacement/ops/${OP_NAME})

if(TORCH_ENABLE_CUDA)
add_pytorch_extension(${TARGET_NAME}_cuda
  src/frequency_repulsion_cuda.cpp
  src/frequency_repulsion_cuda_kernel.cu
  EXTRA_INCLUDE_DIRS ${INCLUDE_DIRS}
  EXTRA_LINK_LIBRARIES ${LINK_LIBS})

install(TARGETS
  ${TARGET_NAME}_cuda
  DESTINATION qplacement/ops/${OP_NAME})
endif(TORCH_ENABLE_CUDA)

file(GLOB INSTALL_SRCS ${CMAKE_CURRENT_SOURCE_DIR}/*.py)
install(FILES ${INSTALL_SRCS} DESTINATION qplacement/ops/${OP_NAME})
