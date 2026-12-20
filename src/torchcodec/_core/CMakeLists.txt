cmake_minimum_required(VERSION 3.18)
project(TorchCodec)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# --- Mars HTHPCC adaptation ---------------------------------------------------
# When HPCC_PATH points at an HTHPCC SDK:
#  * torch's Caffe2 CUDA config short-circuits when the torch::cudart target
#    already exists ("poor man's include guard" in public/cuda.cmake);
#    pre-create it linked against the HTHPCC runtime instead of running CUDA
#    toolkit discovery / enabling CMake's CUDA language. torchcodec contains
#    no .cu sources — CudaDeviceInterface.cpp is plain C++ compiled against
#    torch's CUDA-compat headers. Linking the runtime libs here also
#    completes libtorch_cuda's link closure (a known mars-torch issue that
#    otherwise breaks dlopen of third-party extensions).
#  * the cu-bridge include dir provides the CUDA-compat headers (e.g.
#    cuda_runtime_api.h) that c10/cuda headers pull in; the SDK include dirs
#    provide the runtime headers those bridge headers include in turn.
#  * USE_HPCC is consumed by make_torchcodec_sublibrary() below, which turns
#    it into a per-target compile definition for CudaDeviceInterface.cpp.
set(HPCC_PATH "$ENV{HPCC_PATH}")
if(HPCC_PATH)
    set(USE_HPCC ON)
    if(NOT TARGET torch::cudart)
        add_library(torch::cudart INTERFACE IMPORTED)
        set_target_properties(
            torch::cudart
            PROPERTIES
            INTERFACE_LINK_LIBRARIES
            "${HPCC_PATH}/lib64/libruntime_cu.so;${HPCC_PATH}/lib64/libhcruntime.so"
        )
    endif()
    # The bridge headers (cuda_runtime_api.h & friends) pull in headers from
    # the SDK include tree (runtime types, hpcc_fp16/bfloat16, per-subsystem
    # APIs). Use the same subsystem set cu-bridge's conf.json passes to htcc,
    # plus the SDK include root (misc/...) and common/ (flat hpcc_*.h names).
    # Deliberately NOT a glob over every include subdirectory: e.g.
    # include/thrust/limits.h would hijack the standard <limits.h> that
    # FFmpeg headers include.
    include_directories(
        "${HPCC_PATH}/tools/cu-bridge/include"
        "${HPCC_PATH}/include"
        "${HPCC_PATH}/include/common"
        "${HPCC_PATH}/include/hcr"
    )
    foreach(_torchcodec_hpcc_sub hcblas hccl hcdnn hcfft hchotspot hcimage hcjpeg hcmpp hcpti hcrand hcsolver hcsparse hctx htsml)
        if(IS_DIRECTORY "${HPCC_PATH}/include/${_torchcodec_hpcc_sub}")
            include_directories("${HPCC_PATH}/include/${_torchcodec_hpcc_sub}")
        endif()
    endforeach()
    # conda pythons report Py_ENABLE_SHARED=0 / LDLIBRARY=libpython3.12.a
    # while only shipping libpython3.12.so, which makes FindPython3's
    # Development component fail; probe the build interpreter and seed the
    # cache entries FindPython3 consumes.
    find_package(Python3 ${PYTHON_VERSION} EXACT COMPONENTS Interpreter QUIET)
    if(Python3_Interpreter_FOUND)
        execute_process(
            COMMAND "${Python3_EXECUTABLE}" -c "import sysconfig, os; print(sysconfig.get_config_var('INCLUDEPY'))"
            OUTPUT_VARIABLE _torchcodec_py_inc OUTPUT_STRIP_TRAILING_WHITESPACE)
        execute_process(
            COMMAND "${Python3_EXECUTABLE}" -c "import sysconfig, os; print(os.path.join(sysconfig.get_config_var('LIBDIR'), 'libpython' + sysconfig.get_config_var('VERSION') + '.so'))"
            OUTPUT_VARIABLE _torchcodec_py_lib OUTPUT_STRIP_TRAILING_WHITESPACE)
        if(_torchcodec_py_inc AND EXISTS "${_torchcodec_py_inc}/Python.h")
            set(Python3_INCLUDE_DIR "${_torchcodec_py_inc}" CACHE FILEPATH "Python include directory" FORCE)
        endif()
        if(_torchcodec_py_lib AND EXISTS "${_torchcodec_py_lib}")
            set(Python3_LIBRARY "${_torchcodec_py_lib}" CACHE FILEPATH "Python library" FORCE)
        endif()
    endif()
endif()
# ------------------------------------------------------------------------------

set(PYBIND11_FINDPYTHON ON)
find_package(pybind11 REQUIRED)
find_package(Torch REQUIRED)
find_package(Python3 ${PYTHON_VERSION} EXACT COMPONENTS Development)

if(DEFINED TORCHCODEC_DISABLE_COMPILE_WARNING_AS_ERROR AND TORCHCODEC_DISABLE_COMPILE_WARNING_AS_ERROR)
    set(TORCHCODEC_WERROR_OPTION "")
else()
    set(TORCHCODEC_WERROR_OPTION "-Werror")
endif()

set(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -Wall -Wextra -pedantic ${TORCHCODEC_WERROR_OPTION} ${TORCH_CXX_FLAGS}")

function(make_torchcodec_sublibrary
    library_name
    type
    sources
    library_dependencies)

    add_library(${library_name} ${type} ${sources})
    set_target_properties(${library_name} PROPERTIES CXX_STANDARD 17)
    target_include_directories(${library_name}
        PRIVATE
        ./../../../
        "${TORCH_INSTALL_PREFIX}/include"
        ${Python3_INCLUDE_DIRS}
    )

    # Avoid adding the "lib" prefix which we already add explicitly.
    set_target_properties(${library_name} PROPERTIES PREFIX "")

    target_link_libraries(
        ${library_name}
        PUBLIC
        ${library_dependencies}
    )

    # USE_HPCC: define the macro that disables the NPP-based CUDA frame
    # conversion in CudaDeviceInterface.cpp (NPP is unavailable on HTHPCC).
    if(HPCC_PATH)
        target_compile_definitions(${library_name} PRIVATE USE_HPCC)
    endif()

    if(CMAKE_SYSTEM_NAME STREQUAL "Linux")
        # Force the old-style DT_RPATH instead of DT_RUNPATH so that an
        # embedded RPATH also applies to transitive dependencies.
        target_link_options(
            ${library_name}
            PRIVATE
            "LINKER:--disable-new-dtags"
        )
    endif()

endfunction()

function(make_torchcodec_libraries
    ffmpeg_major_version
    ffmpeg_target)

    # We create three shared libraries per version of FFmpeg, where the version
    # is denoted by N:
    #
    # 1. libtorchcodec_coreN.{ext}: Base library which contains the
    #    implementation of VideoDecoder and everything VideoDecoder needs. On
    #    Linux, {ext} is so. On Mac, it is dylib.
    #
    # 2. libtorchcodec_custom_opsN.{ext}: Implementation of the PyTorch custom
    #    ops. Depends on libtorchcodec_coreN.{ext}. On Linux, {ext} is so.
    #    On Mac, it is dylib.
    #
    # 3. libtorchcodec_pybind_opsN.{ext}: Implementation of the pybind11 ops. We
    #    keep these separate from the PyTorch custom ops because we have to
    #    load these libraries separately on the Python side. Depends on
    #    libtorchcodec_coreN.{ext}. On BOTH Linux and Mac {ext} is so.

    # 1. Create libtorchcodec_coreN.{ext}.
    set(core_library_name "libtorchcodec_core${ffmpeg_major_version}")
    set(core_sources
        AVIOContextHolder.cpp
        AVIOTensorContext.cpp
        FFMPEGCommon.cpp
        Frame.cpp
        DeviceInterface.cpp
        CpuDeviceInterface.cpp
        SingleStreamDecoder.cpp
        Encoder.cpp
    )

    if(ENABLE_CUDA)
	    list(APPEND core_sources CudaDeviceInterface.cpp)
    endif()

    set(core_library_dependencies
        ${ffmpeg_target}
        ${TORCH_LIBRARIES}
    )

    # USE_HPCC: NPP libraries do not exist on the HTHPCC stack; skip linking
    # them. CudaDeviceInterface.cpp is still compiled (ENABLE_CUDA), with its
    # NPP usage replaced by an explicit runtime assert under USE_HPCC.
    if(ENABLE_CUDA AND NOT HPCC_PATH)
        list(APPEND core_library_dependencies
            ${CUDA_nppi_LIBRARY}
            ${CUDA_nppicc_LIBRARY}
        )
    endif()

    make_torchcodec_sublibrary(
        "${core_library_name}"
        SHARED
        "${core_sources}"
        "${core_library_dependencies}"
    )

    # 2. Create libtorchcodec_custom_opsN.{ext}.
    set(custom_ops_library_name "libtorchcodec_custom_ops${ffmpeg_major_version}")
    set(custom_ops_sources
        AVIOTensorContext.cpp
        custom_ops.cpp
    )
    set(custom_ops_dependencies
        ${core_library_name}
        ${Python3_LIBRARIES}
    )
    make_torchcodec_sublibrary(
        "${custom_ops_library_name}"
        SHARED
        "${custom_ops_sources}"
        "${custom_ops_dependencies}"
    )

    # 3. Create libtorchcodec_pybind_opsN.so.
    set(pybind_ops_library_name "libtorchcodec_pybind_ops${ffmpeg_major_version}")
    set(pybind_ops_sources
        AVIOFileLikeContext.cpp
        pybind_ops.cpp
    )
    set(pybind_ops_dependencies
       ${core_library_name}
       pybind11::module # This library dependency makes sure we have the right
                        # Python libraries included as well as all of the right
                        # settings so that we can successfully load the shared
                        # library as a Python module on Mac. If we instead use
                        # ${Python3_LIBRARIES}, it works on Linux but not on
                        # Mac.
    )
    make_torchcodec_sublibrary(
        "${pybind_ops_library_name}"
        MODULE # Note that this not SHARED; otherwise we build the wrong kind
               # of library on Mac. On Mac, SHARED becomes .dylib and MODULE becomes
               # a .so. We want pybind11 libraries to become .so. If this is
               # changed to SHARED, we will be able to succesfully compile a
               # .dylib, but we will not be able to succesfully import that as
               # a Python module on Mac.
        "${pybind_ops_sources}"
        "${pybind_ops_dependencies}"
    )
    # pybind11 limits the visibility of symbols in the shared library to prevent
    # stray initialization of py::objects. The rest of the object code must
    # match. See:
    #   https://pybind11.readthedocs.io/en/stable/faq.html#someclass-declared-with-greater-visibility-than-the-type-of-its-field-someclass-member-wattributes
    target_compile_options(
        ${pybind_ops_library_name}
        PUBLIC
      "-fvisibility=hidden"
    )
    # The value we use here must match the value we return from
    # _get_pybind_ops_module_name() on the Python side. If the values do not
    # match, then we will be unable to import the C++ shared library as a
    # Python module at runtime.
    target_compile_definitions(
        ${pybind_ops_library_name}
        PRIVATE
        PYBIND_OPS_MODULE_NAME=core_pybind_ops
    )
    # If we don't make sure this flag is set, we run into segfauls at import
    # time on Mac. See:
    #    https://github.com/pybind/pybind11/issues/3907#issuecomment-1170412764
    target_link_options(
        ${pybind_ops_library_name}
        PUBLIC
        "LINKER:-undefined,dynamic_lookup"
    )

    # Install all libraries.
    set(
        all_libraries
        ${core_library_name}
        ${custom_ops_library_name}
        ${pybind_ops_library_name}
    )

    # The install step is invoked within CMakeBuild.build_library() in
    # setup.py and just copies the built files from the temp
    # cmake/setuptools build folder into the CMAKE_INSTALL_PREFIX folder. We
    # still need to manually pass "DESTINATION ..." for cmake to copy those
    # files in CMAKE_INSTALL_PREFIX instead of CMAKE_INSTALL_PREFIX/lib.
    install(
        TARGETS ${all_libraries}
        LIBRARY DESTINATION ${CMAKE_INSTALL_PREFIX}
    )
endfunction()

if(DEFINED ENV{BUILD_AGAINST_ALL_FFMPEG_FROM_S3})
    message(
        STATUS
        "Building and dynamically linking libtorchcodec against our pre-built
        non-GPL FFmpeg libraries. These libraries are only used at build time,
        you still need a different FFmpeg to be installed for run time!"
    )

    # This will expose the ffmpeg4, ffmpeg5, ffmpeg6, and ffmpeg7 targets
    include(
        ${CMAKE_CURRENT_SOURCE_DIR}/fetch_and_expose_non_gpl_ffmpeg_libs.cmake
    )

    make_torchcodec_libraries(7 ffmpeg7)
    make_torchcodec_libraries(6 ffmpeg6)
    make_torchcodec_libraries(4 ffmpeg4)
    make_torchcodec_libraries(5 ffmpeg5)
else()
    message(
        STATUS
        "Building and dynamically linking libtorchcodec against the installed
        FFmpeg libraries. This require pkg-config to be installed. If you have
        installed FFmpeg from conda, make sure pkg-config is installed from
        conda as well."
    )
    # USE_HPCC: when HPCC_PATH points at an HTHPCC SDK, build against the
    # SDK's FFmpeg. The SDK ships as a tar extraction, so the prefix paths
    # inside its .pc files are not valid and pkg-config cannot provide usable
    # include/link directories; read the version metadata from libavcodec.pc
    # directly and wire the paths manually. pkg-config is not required in
    # this mode.
    set(HPCC_PATH "$ENV{HPCC_PATH}")
    if(HPCC_PATH)
        file(
            STRINGS
            "${HPCC_PATH}/ffmpeg/lib/pkgconfig/libavcodec.pc" libavcodec_pc_lines
            REGEX
            "^Version:"
        )
        if(NOT libavcodec_pc_lines)
            message(
                FATAL_ERROR
                "HPCC_PATH is set but no libavcodec.pc found under ${HPCC_PATH}/ffmpeg"
            )
        endif()
        string(
            REGEX REPLACE "^Version:[ \t]*" "" libavcodec_version
            "${libavcodec_pc_lines}"
        )
    else()
        find_package(PkgConfig REQUIRED)
        pkg_check_modules(LIBAV REQUIRED IMPORTED_TARGET
            libavdevice
            libavfilter
            libavformat
            libavcodec
            libavutil
            libswresample
            libswscale
        )
        set(libavcodec_version "${LIBAV_libavcodec_VERSION}")
    endif()

    # Split libavcodec's version string by '.' and convert it to a list
    string(REPLACE "." ";" libavcodec_version_list ${libavcodec_version})
    # Get the first element of the list, which is the major version
    list(GET libavcodec_version_list 0 libavcodec_major_version)

    if (${libavcodec_major_version} STREQUAL "58")
        set(ffmpeg_major_version "4")
    elseif (${libavcodec_major_version} STREQUAL "59")
        set(ffmpeg_major_version "5")
    elseif (${libavcodec_major_version} STREQUAL "60")
        set(ffmpeg_major_version "6")
    elseif (${libavcodec_major_version} STREQUAL "61")
        set(ffmpeg_major_version "7")
    else()
        message(
            FATAL_ERROR
            "Unsupported libavcodec version: ${libavcodec_major_version}"
        )
    endif()

    # USE_HPCC: manual include/link wiring for the SDK FFmpeg (see above).
    if(HPCC_PATH)
        add_library(PkgConfig::LIBAV_HPCC INTERFACE IMPORTED)
        target_include_directories(
            PkgConfig::LIBAV_HPCC INTERFACE "${HPCC_PATH}/ffmpeg/include"
        )
        target_link_directories(
            PkgConfig::LIBAV_HPCC INTERFACE "${HPCC_PATH}/ffmpeg/lib"
        )
        target_link_libraries(
            PkgConfig::LIBAV_HPCC
            INTERFACE
            avdevice
            avfilter
            avformat
            avcodec
            avutil
            swresample
            swscale
        )
        make_torchcodec_libraries(${ffmpeg_major_version} PkgConfig::LIBAV_HPCC)
    else()
        make_torchcodec_libraries(${ffmpeg_major_version} PkgConfig::LIBAV)
    endif()

    # Expose these values updwards so that the test compilation does not need
    # to re-figure it out. FIXME: it's not great that we just copy-paste the
    # library names.
    set(libtorchcodec_library_name "libtorchcodec_core${ffmpeg_major_version}" PARENT_SCOPE)
    set(libtorchcodec_custom_ops_name "libtorchcodec_custom_ops${ffmpeg_major_version}" PARENT_SCOPE)
    if(HPCC_PATH)
        set(libav_include_dirs "${HPCC_PATH}/ffmpeg/include" PARENT_SCOPE)
    else()
        set(libav_include_dirs ${LIBAV_INCLUDE_DIRS} PARENT_SCOPE)
    endif()
endif()
