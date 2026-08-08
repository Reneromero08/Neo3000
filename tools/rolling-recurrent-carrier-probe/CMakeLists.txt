set(TARGET llama-rolling-recurrent-carrier-probe)
add_executable(
    ${TARGET}
    rolling-recurrent-carrier-probe.cpp
    ../recurrent-carrier-probe/recurrent-carrier-evidence.cpp)
target_include_directories(
    ${TARGET}
    PRIVATE
    ${CMAKE_SOURCE_DIR}/src
    ${CMAKE_SOURCE_DIR}/tools/recurrent-carrier-probe)
target_link_libraries(${TARGET} PRIVATE llama-common llama ${CMAKE_THREAD_LIBS_INIT})
target_compile_features(${TARGET} PRIVATE cxx_std_17)

if(LLAMA_TOOLS_INSTALL)
    install(TARGETS ${TARGET} RUNTIME)
endif()
