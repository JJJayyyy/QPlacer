add_subdirectory(utility)
add_subdirectory(draw_place)
add_subdirectory(frequency_repulsion)
add_subdirectory(lcoupler_legalize)
add_subdirectory(qubit_legalize)
add_subdirectory(legality_check)

if(CUDA_FOUND AND TORCH_ENABLE_CUDA)
    set(QPLACER_CUDA_FOUND_STR "TRUE")
else()
    set(QPLACER_CUDA_FOUND_STR "FALSE")
endif()

if(CAIRO_FOUND)
    set(QPLACER_CAIRO_FOUND_STR "TRUE")
else()
    set(QPLACER_CAIRO_FOUND_STR "FALSE")
endif()

configure_file(
    "${CMAKE_CURRENT_SOURCE_DIR}/configure.py.in"
    "${CMAKE_CURRENT_BINARY_DIR}/configure.py"
    @ONLY
)

install(FILES "${CMAKE_CURRENT_BINARY_DIR}/configure.py" DESTINATION qplacement/)
install(FILES "${CMAKE_CURRENT_BINARY_DIR}/configure.py" DESTINATION dreamplace/)
