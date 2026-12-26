cmake_minimum_required(VERSION 3.14)

project(Qplacer LANGUAGES CXX)
set(CMAKE_VERBOSE_MAKEFILE ON)

if (CMAKE_INSTALL_PREFIX_INITIALIZED_TO_DEFAULT)
    set (CMAKE_INSTALL_PREFIX "${CMAKE_CURRENT_SOURCE_DIR}/install" CACHE PATH "Prefix prepended to install directories" FORCE)
endif()
message(STATUS "CMAKE_INSTALL_PREFIX: ${CMAKE_INSTALL_PREFIX}")

if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE "Release" CACHE STRING "Choose the type of build, options are: Debug Release." FORCE)
endif(NOT CMAKE_BUILD_TYPE)
message(STATUS "CMAKE_BUILD_TYPE: ${CMAKE_BUILD_TYPE}")

if(CMAKE_CXX_FLAGS)
    string(REGEX REPLACE "-std=c\\+\\+([0-9a-z]+)" " " CMAKE_CXX_FLAGS_INIT ${CMAKE_CXX_FLAGS})
endif(CMAKE_CXX_FLAGS)
set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS_INIT}" CACHE STRING "Flags used by the compiler during all build types." FORCE)

set(CMAKE_MODULE_PATH ${CMAKE_MODULE_PATH} "${CMAKE_CURRENT_SOURCE_DIR}/qplacer/cmake")

set(CUDA_USE_STATIC_CUDA_RUNTIME OFF)
set(CUDA_PROPAGATE_HOST_FLAGS ON)
set(CMAKE_INSTALL_RPATH_USE_LINK_PATH TRUE)

include(qplacer/cmake/TorchExtension.cmake)

# Match PyTorch's _GLIBCXX_USE_CXX11_ABI automatically unless explicitly overridden
if(NOT DEFINED CMAKE_CXX_ABI OR "${CMAKE_CXX_ABI}" STREQUAL "")
    set(CMAKE_CXX_ABI ${TORCH_CXX_ABI} CACHE STRING "Choose the value for _GLIBCXX_USE_CXX11_ABI, options are: 0|1." FORCE)
endif()
message(STATUS "CMAKE_CXX_ABI: _GLIBCXX_USE_CXX11_ABI=${CMAKE_CXX_ABI}")
add_definitions(-D_GLIBCXX_USE_CXX11_ABI=${CMAKE_CXX_ABI})

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set_property(GLOBAL PROPERTY POSITION_INDEPENDENT_CODE TRUE)

if(APPLE)
    # Help CMake locate Homebrew/Conda libomp on macOS
    foreach(_omp_prefix "/opt/homebrew/opt/libomp" "/usr/local/opt/libomp" "$ENV{CONDA_PREFIX}")
        if(EXISTS "${_omp_prefix}/include/omp.h")
            list(APPEND CMAKE_PREFIX_PATH "${_omp_prefix}")
            if(NOT OpenMP_CXX_FLAGS)
                set(OpenMP_CXX_FLAGS "-Xpreprocessor -fopenmp -I${_omp_prefix}/include")
                set(OpenMP_CXX_LIB_NAMES "omp")
                set(OpenMP_omp_LIBRARY "${_omp_prefix}/lib/libomp.dylib")
            endif()
            break()
        endif()
    endforeach()
endif()

find_package(OpenMP REQUIRED)
find_package(ZLIB REQUIRED)
set(Boost_NO_BOOST_CMAKE TRUE)
find_package(Boost 1.55.0 REQUIRED)
message(STATUS "Boost_INCLUDE_DIRS = ${Boost_INCLUDE_DIRS}")

get_filename_component(OPS_DIR ${CMAKE_CURRENT_SOURCE_DIR}/qplacer/qplacer_engine/ops ABSOLUTE)
get_filename_component(UTILITY_LIBRARY_DIRS ${CMAKE_CURRENT_BINARY_DIR}/qplacer/qplacer_engine/ops/utility ABSOLUTE)
message(STATUS "OPS_DIR ${OPS_DIR}")
message(STATUS "UTILITY_LIBRARY_DIRS ${UTILITY_LIBRARY_DIRS}")

option(INSTALL_BACKUP "Enable qplacer backup thirdparty" ON)
set(LIMBO_SOURCE_DIR ${CMAKE_CURRENT_SOURCE_DIR}/thirdparty/Limbo_qplacer_backup)
set(LIMBO_BINARY_DIR ${CMAKE_CURRENT_BINARY_DIR}/thirdparty/Limbo_qplacer_backup)
find_path(LEMON_SOURCE_DIR lemon PATHS ${CMAKE_CURRENT_SOURCE_DIR}/thirdparty/Limbo_qplacer_backup/limbo/thirdparty/* NO_DEFAULT_PATH)

message(STATUS "LIMBO_SOURCE_DIR ${LIMBO_SOURCE_DIR}")
message(STATUS "LIMBO_BINARY_DIR ${LIMBO_BINARY_DIR}")

set(LEMON_INCLUDE_DIRS "${LEMON_SOURCE_DIR}")
string(REPLACE ${CMAKE_CURRENT_SOURCE_DIR} ${CMAKE_CURRENT_BINARY_DIR} LEMON_BINARY_DIR ${LEMON_SOURCE_DIR})
list(APPEND LEMON_INCLUDE_DIRS "${LEMON_BINARY_DIR}")
set(LEMON_LINK_DIRS ${LEMON_BINARY_DIR}/lemon)
message(STATUS "LEMON_INCLUDE_DIRS ${LEMON_INCLUDE_DIRS}")
message(STATUS "LEMON_LINK_DIRS ${LEMON_LINK_DIRS}")

if(CUDA_FOUND AND TORCH_ENABLE_CUDA)
    if (${CUDA_VERSION_MAJOR} VERSION_GREATER_EQUAL "11")
        set(CUB_DIR ${CUDA_INCLUDE_DIRS})
    else()
        set(CUB_DIR ${CMAKE_CURRENT_SOURCE_DIR}/thirdparty/cub)
    endif()
    message(STATUS "CUB_DIR ${CUB_DIR}")

    if (NOT CMAKE_CUDA_ARCHITECTURES)
        set(CMAKE_CUDA_ARCHITECTURES 6.0 6.1 7.0)
        if (${CUDA_VERSION_MAJOR} VERSION_GREATER "9")
            list(APPEND CMAKE_CUDA_ARCHITECTURES 7.5)
        endif()
        if (${CUDA_VERSION_MAJOR} VERSION_GREATER "10")
            list(APPEND CMAKE_CUDA_ARCHITECTURES 8.0 8.6)
        endif()
        if (${CUDA_VERSION_MAJOR} VERSION_GREATER "11")
            list(APPEND CMAKE_CUDA_ARCHITECTURES 8.9 9.0)
        endif()
    endif()

    cuda_select_nvcc_arch_flags(CUDA_ARCH_FLAGS ${CMAKE_CUDA_ARCHITECTURES})
    message(STATUS "CUDA_ARCH_FLAGS: ${CUDA_ARCH_FLAGS}")
    list(APPEND CUDA_NVCC_FLAGS ${CUDA_ARCH_FLAGS} --compiler-options;-fPIC)
endif()

add_subdirectory(thirdparty)
add_subdirectory(qplacer/qplacer_engine/ops)
