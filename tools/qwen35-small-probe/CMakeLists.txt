cmake_minimum_required(VERSION 3.18)
project(neo_small_cpu LANGUAGES C CXX)

# Standalone, deliberately independent of the Agents-A1 experiment and server.
if(NOT CMAKE_SYSTEM_NAME STREQUAL "Linux")
    message(FATAL_ERROR "The small-model guard requires Linux cgroup v2")
endif()
foreach(flag BUILD_SHARED_LIBS LLAMA_BUILD_COMMON LLAMA_BUILD_TESTS
        LLAMA_BUILD_TOOLS LLAMA_BUILD_EXAMPLES LLAMA_BUILD_APP LLAMA_BUILD_SERVER
        LLAMA_USE_SYSTEM_GGML GGML_BACKEND_DL GGML_CUDA GGML_HIP GGML_MUSA
        GGML_VULKAN GGML_METAL GGML_OPENCL GGML_SYCL GGML_RPC GGML_CANN
        GGML_WEBGPU GGML_BLAS GGML_OPENMP GGML_CCACHE GGML_OPENVINO
        GGML_VIRTGPU GGML_VIRTGPU_BACKEND GGML_ZDNN GGML_ZENDNN GGML_HEXAGON)
    set(${flag} OFF CACHE BOOL "Standalone CPU probe" FORCE)
endforeach()
set(GGML_CPU ON CACHE BOOL "Standalone CPU probe" FORCE)
get_filename_component(NEO_ROOT "../.." ABSOLUTE)
add_subdirectory("${NEO_ROOT}" neo EXCLUDE_FROM_ALL)
find_package(OpenSSL REQUIRED COMPONENTS Crypto)
set(EVIDENCE_DIR "${NEO_ROOT}/tools/recurrent-carrier-probe")
add_executable(neo-qwen35-small probe.cpp "${EVIDENCE_DIR}/recurrent-carrier-evidence.cpp")
target_include_directories(neo-qwen35-small PRIVATE "${NEO_ROOT}/src" "${NEO_ROOT}/vendor" "${EVIDENCE_DIR}")
target_link_libraries(neo-qwen35-small PRIVATE llama OpenSSL::Crypto)
target_compile_features(neo-qwen35-small PRIVATE cxx_std_17)

# Synthetic link inference uses the same CPU cache without a GGUF or server.
add_executable(neo-adaptive adaptive.cpp)
target_include_directories(neo-adaptive PRIVATE "${NEO_ROOT}/src" "${NEO_ROOT}/vendor")
target_link_libraries(neo-adaptive PRIVATE llama OpenSSL::Crypto)
target_compile_features(neo-adaptive PRIVATE cxx_std_17)
