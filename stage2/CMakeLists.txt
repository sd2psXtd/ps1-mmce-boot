# FreePSXBoot fast-load stage 2 (MIPS-I), built with cmake/mipsel-toolchain.cmake.
# Output: stage2.bin, a raw image linked at PSX_BOOTSTRAP_ADDRESS.
cmake_minimum_required(VERSION 3.20)
project(mmce_boot_stage2 C ASM)

set(LOADER_LAYOUT_LD "" CACHE FILEPATH "loader-layout.ld from ps1-exe-loader (PSX_BOOTSTRAP_*)")
if(NOT EXISTS "${LOADER_LAYOUT_LD}")
    message(FATAL_ERROR "LOADER_LAYOUT_LD must name the generated loader-layout.ld")
endif()
get_filename_component(layout_dir "${LOADER_LAYOUT_LD}" DIRECTORY)

# FreePSXBoot's stage 2 code generation (upstream common.mk, Release).
set(arch -march=mips1 -mabi=32 -EL -fno-pic -mno-shared -mno-abicalls -mfp32
    -fno-stack-protector -nostdlib -ffreestanding)

add_executable(stage2 stage2.c crt0.s handoff.s)
set_target_properties(stage2 PROPERTIES SUFFIX .elf)
target_include_directories(stage2 PRIVATE include)
target_compile_options(stage2 PRIVATE ${arch} -g
    $<$<COMPILE_LANGUAGE:C>:-Os -flto -ffunction-sections -mno-gpopt -fomit-frame-pointer
                            -fno-builtin -fno-strict-aliasing -Wall -Wextra>)
target_link_options(stage2 PRIVATE ${arch} -g -Os -flto -static -Wl,--gc-sections
    -Wl,--build-id=none -Wl,--no-warn-rwx-segments
    "-Wl,-Map=${CMAKE_CURRENT_BINARY_DIR}/stage2.map"
    "-L${layout_dir}" "-T${CMAKE_CURRENT_SOURCE_DIR}/stage2.ld")
set_property(TARGET stage2 APPEND PROPERTY LINK_DEPENDS
    "${CMAKE_CURRENT_SOURCE_DIR}/stage2.ld" "${LOADER_LAYOUT_LD}")

add_custom_command(TARGET stage2 POST_BUILD
    COMMAND ${CMAKE_OBJCOPY} -O binary $<TARGET_FILE:stage2> "${CMAKE_CURRENT_BINARY_DIR}/stage2.bin"
    BYPRODUCTS "${CMAKE_CURRENT_BINARY_DIR}/stage2.bin" VERBATIM)
