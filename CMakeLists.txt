cmake_minimum_required(VERSION 3.20)
project(ps1_mmce_boot VERSION 1.0.0 LANGUAGES C CXX)

# MMCE Boot: FreePSXBoot memory card images that start ps1-exe-loader, which
# boots BOOT.EXE from the SD card of an MMCE device (e.g. sd2psXtd).
#
#   host       freepsxboot-builder (builder/)
#   MIPS-I     stage 2 (stage2/) and mmce-loader.exe (ps1-exe-loader), as
#              cross-compiled sub-builds
#   images     <build>/images: cards, IMAGES.md, sd2psx-sd/ package

include(ExternalProject)
find_package(Python3 REQUIRED COMPONENTS Interpreter)

set(LOADER_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../ps1-exe-loader" CACHE PATH "ps1-exe-loader checkout")
set(SDK_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../ps1-mmce" CACHE PATH "ps1-mmce checkout")
set(MIPS_PREFIX "mipsel-linux-gnu-" CACHE STRING "MIPS cross tool prefix")
set(MMCE_BOOT_SD_MODE "superfast" CACHE STRING "Image type in the sd2psx package (normal or superfast)")
set_property(CACHE MMCE_BOOT_SD_MODE PROPERTY STRINGS normal superfast)
set(MMCE_BOOT_EXE "" CACHE FILEPATH "Optional program to include as BOOT.EXE in the sd2psx package")
foreach(path LOADER_ROOT SDK_ROOT)
    if(NOT EXISTS "${${path}}/CMakeLists.txt")
        message(FATAL_ERROR "${path} (${${path}}) is not a checkout; see README.md")
    endif()
endforeach()

# The loader's memory layout is the single source for every address used here.
set(layout_tool "${LOADER_ROOT}/tools/loader_layout.py")
set(layout_ld "${CMAKE_CURRENT_BINARY_DIR}/loader-layout.ld")
execute_process(COMMAND "${Python3_EXECUTABLE}" -c
    "import runpy,sys;L=runpy.run_path(sys.argv[1])['LAYOUT'];print(L['PSX_BOOTSTRAP_ADDRESS'],L['PSX_BOOTSTRAP_LIMIT'])"
    "${layout_tool}" OUTPUT_VARIABLE layout COMMAND_ERROR_IS_FATAL ANY)
separate_arguments(layout)
list(GET layout 0 bootstrap_address)
list(GET layout 1 bootstrap_limit)
math(EXPR bootstrap_window "${bootstrap_limit} - ${bootstrap_address}")
add_custom_command(OUTPUT "${layout_ld}"
    COMMAND "${Python3_EXECUTABLE}" "${layout_tool}" "${layout_ld}"
    DEPENDS "${layout_tool}" "${LOADER_ROOT}/src/loader_layout.h" VERBATIM)
add_custom_target(loader_layout DEPENDS "${layout_ld}")

# Stage 2 (MIPS-I).
set(stage2_dir "${CMAKE_CURRENT_BINARY_DIR}/stage2")
ExternalProject_Add(stage2
    SOURCE_DIR "${CMAKE_CURRENT_SOURCE_DIR}/stage2"
    BINARY_DIR "${stage2_dir}"
    CMAKE_ARGS
        "-DCMAKE_TOOLCHAIN_FILE=${CMAKE_CURRENT_SOURCE_DIR}/cmake/mipsel-toolchain.cmake"
        "-DMIPS_PREFIX=${MIPS_PREFIX}" "-DLOADER_LAYOUT_LD=${layout_ld}"
    INSTALL_COMMAND ""
    BUILD_ALWAYS ON
    BUILD_BYPRODUCTS "${stage2_dir}/stage2.bin"
    DEPENDS loader_layout)

# The payload: ps1-exe-loader's standalone MMCE loader (MIPS-I).
set(loader_dir "${CMAKE_CURRENT_BINARY_DIR}/loader")
ExternalProject_Add(loader
    SOURCE_DIR "${LOADER_ROOT}"
    BINARY_DIR "${loader_dir}"
    CMAKE_ARGS "-DCMAKE_TOOLCHAIN_FILE=${LOADER_ROOT}/cmake/ps1-toolchain.cmake" "-DSDK_ROOT=${SDK_ROOT}"
    BUILD_COMMAND ${CMAKE_COMMAND} --build . --target mmce-loader_exe
    INSTALL_COMMAND ""
    BUILD_ALWAYS ON
    BUILD_BYPRODUCTS "${loader_dir}/mmce-loader.exe")

# Host builder with the stage 2 image embedded.
set(generated "${CMAKE_CURRENT_BINARY_DIR}/generated")
add_custom_command(OUTPUT "${generated}/stage2-bin.h"
    COMMAND ${CMAKE_COMMAND} -E make_directory "${generated}"
    COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/bin2header.py"
        "${stage2_dir}/stage2.bin" "${generated}/stage2-bin.h" --limit ${bootstrap_window}
    DEPENDS stage2 "${stage2_dir}/stage2.bin" tools/bin2header.py VERBATIM)
add_executable(freepsxboot-builder builder/builder.cc "${generated}/stage2-bin.h")
target_include_directories(freepsxboot-builder PRIVATE builder "${generated}")
target_compile_features(freepsxboot-builder PRIVATE cxx_std_17)
target_compile_definitions(freepsxboot-builder PRIVATE PSX_BOOTSTRAP_ADDRESS=${bootstrap_address})

# Images.
set(images "${CMAKE_CURRENT_BINARY_DIR}/images")
set(make_images "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/make_images.py"
    --builder $<TARGET_FILE:freepsxboot-builder>
    --builder-source "${CMAKE_CURRENT_SOURCE_DIR}/builder/builder.cc"
    --payload "${loader_dir}/mmce-loader.exe" --stage2 "${stage2_dir}/stage2.bin"
    --layout "${layout_tool}" --out "${images}" --sd-mode ${MMCE_BOOT_SD_MODE})
if(MMCE_BOOT_EXE)
    list(APPEND make_images --boot-exe "${MMCE_BOOT_EXE}")
endif()
add_custom_command(OUTPUT "${images}/IMAGES.md"
    COMMAND ${make_images}
    DEPENDS freepsxboot-builder loader "${loader_dir}/mmce-loader.exe" "${stage2_dir}/stage2.bin"
        tools/make_images.py tools/verify_images.py ${MMCE_BOOT_EXE}
    VERBATIM)
add_custom_target(images ALL DEPENDS "${images}/IMAGES.md")

enable_testing()
add_test(NAME verify_images
    COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/tools/verify_images.py" "${images}"
        --payload "${loader_dir}/mmce-loader.exe" --stage2 "${stage2_dir}/stage2.bin")
