# MIPS-I cross compiler for the stage 2 build. Code generation flags live in
# stage2/CMakeLists.txt; this file only selects the tools.
set(CMAKE_SYSTEM_NAME Generic)
set(CMAKE_SYSTEM_PROCESSOR mipsel)
set(MIPS_PREFIX "mipsel-linux-gnu-" CACHE STRING "Cross tool prefix (e.g. mipsel-none-elf-)")
set(CMAKE_C_COMPILER ${MIPS_PREFIX}gcc)
set(CMAKE_ASM_COMPILER ${MIPS_PREFIX}gcc)
set(CMAKE_OBJCOPY ${MIPS_PREFIX}objcopy CACHE FILEPATH "objcopy")
set(CMAKE_TRY_COMPILE_TARGET_TYPE STATIC_LIBRARY)
