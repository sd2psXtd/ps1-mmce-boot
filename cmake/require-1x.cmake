# require_1x(<checkout> <cmake project name> <label>): fail unless the checkout
# declares project(<name> VERSION 1.x.y).
function(require_1x root name label)
    file(STRINGS "${root}/CMakeLists.txt" line REGEX "^project\\(${name} VERSION ")
    string(REGEX MATCH "VERSION ([0-9]+\\.[0-9]+\\.[0-9]+)" found "${line}")
    set(version "${CMAKE_MATCH_1}")
    if(NOT version OR version VERSION_LESS 1.0.0 OR NOT version VERSION_LESS 2.0.0)
        message(FATAL_ERROR "${label} 1.x (1.0.0 or newer) is required in ${root}; found '${version}'")
    endif()
    message(STATUS "${label} ${version}: ${root}")
endfunction()
