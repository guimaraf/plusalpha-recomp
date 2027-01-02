cmake_minimum_required(VERSION 3.24)
project(StreetFighterEXPlusAlphaRecomp C CXX)

set(CMAKE_C_STANDARD 11)
set(CMAKE_CXX_STANDARD 17)
set(PSXRECOMP_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../psxrecomp" CACHE PATH "PSXRecomp framework")
set(RECOMP_UI_ROOT "${CMAKE_CURRENT_SOURCE_DIR}/../recomp-ui" CACHE PATH "Shared launcher")
# This title is qualified against the owner's SCPH-1001 dump, not OpenBIOS.
# Override an earlier build cache too: only this backend may enter the registry.
set(PSXRECOMP_BIOS_STEMS "SCPH1001" CACHE STRING "Required retail BIOS backend" FORCE)
set(PSXRECOMP_BIOS_STEM "SCPH1001" CACHE STRING "Primary BIOS backend" FORCE)
set(PSXRECOMP_BIOS_PROFILE "${PSXRECOMP_ROOT}/bios/SCPH1001.toml" CACHE FILEPATH "Retail BIOS profile" FORCE)
option(PSX_NETPLAY "Enable online lobby and rollback" ON)
option(PSX_RECOMP_UI "Build the shared launcher" ON)
option(PSX_SETUP_WIZARD "Enable local generation wizard" ON)
option(BUILD_DECOUPLED_LAUNCHER "Build the official setup host without game C" OFF)
set(PSX_NET_LOBBY_DEFAULT_URL "ws://netplay.retcomm.net:8765" CACHE STRING "Default lobby server")
set(PSX_STATIC_OVERLAY_DIR "${CMAKE_CURRENT_SOURCE_DIR}/generated-online/retained-overlays" CACHE PATH "Verified retained static sources")
set(PSX_OVERLAY_SOURCE "retained" CACHE STRING "Overlay source: aot (generated from the disc) or retained")
set_property(CACHE PSX_OVERLAY_SOURCE PROPERTY STRINGS aot retained)
set(_PSX_DEFAULT_APP_ICON "${CMAKE_CURRENT_SOURCE_DIR}/../gameFiles/icon/alpha256.ico")
set(PSX_APP_ICON "${_PSX_DEFAULT_APP_ICON}" CACHE FILEPATH "Application icon")
# Builds configurados antes da mudanca para gameFiles/ guardam ../icon/ no cache: volta ao padrao
# quando o caminho em cache nao existe mais (um -DPSX_APP_ICON valido continua valendo).
if(NOT EXISTS "${PSX_APP_ICON}")
    message(STATUS "PSX_APP_ICON em cache nao existe (${PSX_APP_ICON}); usando ${_PSX_DEFAULT_APP_ICON}")
    set(PSX_APP_ICON "${_PSX_DEFAULT_APP_ICON}" CACHE FILEPATH "Application icon" FORCE)
endif()

if(CMAKE_SYSTEM_NAME STREQUAL "WindowsStore")
    message(FATAL_ERROR "This migration targets desktop netplay. Use the versioned baseline for UWP.")
endif()
if(PSX_NETPLAY AND NOT PSX_RECOMP_UI)
    message(FATAL_ERROR "PSX_NETPLAY requires PSX_RECOMP_UI for the lobby.")
endif()
foreach(_dep "${PSXRECOMP_ROOT}/runtime/runtime.cmake"
             "${RECOMP_UI_ROOT}/recomp_ui.cmake")
    if(NOT EXISTS "${_dep}")
        message(FATAL_ERROR "Missing ${_dep}. Run git submodule update --init --recursive.")
    endif()
endforeach()
if(PSX_NETPLAY)
    foreach(_dep "${PSXRECOMP_ROOT}/lib/recomp-net/CMakeLists.txt"
                 "${PSXRECOMP_ROOT}/lib/retcomm-rbengine/CMakeLists.txt")
        if(NOT EXISTS "${_dep}")
            message(FATAL_ERROR "Missing ${_dep}. Run git submodule update --init --recursive.")
        endif()
    endforeach()
endif()

# Keep the old S1-309 generated C and caches separate: their ABI differs.
# PSX_GENERATED_DIR: diretorio de fontes geradas (padrao generated-online); o build isolado
# por lote (build_online.ps1 -GeneratedDir) aponta para <build>/generated.
set(PSX_GENERATED_DIR "${CMAKE_CURRENT_SOURCE_DIR}/generated-online" CACHE PATH "Generated main-EXE sources")
set(_generated "${PSX_GENERATED_DIR}")
set(_dispatch "${_generated}/SLUS_005.48_dispatch.c")
if(BUILD_DECOUPLED_LAUNCHER)
    set(PSXRECOMP_FORCE_SETUP_HOST ON CACHE BOOL "Build setup host" FORCE)
else()
    set(PSXRECOMP_FORCE_SETUP_HOST OFF CACHE BOOL "Build setup host" FORCE)
    set(PSXRECOMP_REQUIRE_GAME_C ON CACHE BOOL "Require current game C" FORCE)
    if(NOT EXISTS "${_dispatch}")
        message(FATAL_ERROR "Generate current sources into generated-online first. See ONLINE.md. Do not reuse S1-309 generated/.")
    endif()
endif()

set(_overlay_args)
if(NOT BUILD_DECOUPLED_LAUNCHER)
    if(NOT PSX_OVERLAY_SOURCE STREQUAL "aot" AND NOT PSX_OVERLAY_SOURCE STREQUAL "retained")
        message(FATAL_ERROR "PSX_OVERLAY_SOURCE must be aot or retained, got '${PSX_OVERLAY_SOURCE}'.")
    endif()
    if(NOT PSX_STATIC_OVERLAY_DIR)
        message(FATAL_ERROR "This port requires a verified static overlay set. Run tools/build_online.ps1.")
    endif()
    file(REAL_PATH "${PSX_STATIC_OVERLAY_DIR}" _static_dir)
    if(PSX_OVERLAY_SOURCE STREQUAL "aot")
        # Overlays generated from the original disc by aot_overlay_pipeline.py static.
        if(NOT EXISTS "${_static_dir}/AOT_STATIC_AUDIT.json")
            message(FATAL_ERROR "Missing AOT static audit receipt. Run tools/build_online.ps1.")
        endif()
        file(READ "${_static_dir}/AOT_STATIC_AUDIT.json" _receipt)
        string(JSON _pairs_valid GET "${_receipt}" all_pairs_valid)
        string(JSON _guards_match GET "${_receipt}" all_guards_match_known_input_bytes)
        string(JSON _recipes GET "${_receipt}" recipe_count)
        string(JSON _variants GET "${_receipt}" published_variants)
        string(JSON _file_count LENGTH "${_receipt}" files)
        if(NOT _pairs_valid OR NOT _guards_match)
            message(FATAL_ERROR "AOT static audit did not validate every pair and guard.")
        endif()
        # Expected record count comes from the AOT profile (59 stock images + the generated
        # Sagat/Evil Sakura variants), so the two cannot drift apart.
        file(READ "${CMAKE_CURRENT_SOURCE_DIR}/aot/overlays.json" _aot_profile)
        string(JSON _expected_recipes GET "${_aot_profile}" expected_records)
        if(NOT _recipes EQUAL _expected_recipes OR NOT _variants GREATER 0)
            message(FATAL_ERROR "Incomplete AOT static coverage (${_recipes} recipes, ${_variants} variants).")
        endif()
        math(EXPR _last "${_file_count} - 1")
        foreach(_index RANGE 0 ${_last})
            string(JSON _file MEMBER "${_receipt}" files ${_index})
            string(JSON _expected_hash GET "${_receipt}" files "${_file}")
            if(NOT _file MATCHES "^overlays_static(_[0-9][0-9][0-9][0-9])?[.]c$")
                message(FATAL_ERROR "Invalid AOT source name: ${_file}")
            endif()
            if(NOT EXISTS "${_static_dir}/${_file}")
                message(FATAL_ERROR "Missing AOT source: ${_file}. Re-run tools/build_online.ps1.")
            endif()
            file(SHA256 "${_static_dir}/${_file}" _actual_hash)
            if(NOT _actual_hash STREQUAL _expected_hash)
                message(FATAL_ERROR "AOT source changed: ${_file}. Re-run tools/build_online.ps1.")
            endif()
        endforeach()
        file(GLOB _aot_units "${_static_dir}/overlays_static_[0-9][0-9][0-9][0-9].c")
        list(LENGTH _aot_units _actual_units)
        math(EXPR _expected_units "${_file_count} - 1")
        if(NOT _actual_units EQUAL _expected_units)
            message(FATAL_ERROR "Unexpected AOT source set (${_actual_units} units, receipt lists ${_expected_units}).")
        endif()
        set_source_files_properties(${_aot_units} PROPERTIES COMPILE_DEFINITIONS "PSX_NO_DEBUG_TOOLS=1")
        message(STATUS "AOT static overlays verified: ${_recipes} recipes, ${_variants} variants, ${_actual_units} C units")
        list(APPEND _overlay_args GAME_OVERLAY_STATIC_C "${_static_dir}/overlays_static.c")
    else()
        if(NOT EXISTS "${_static_dir}/retained_coverage.json")
            message(FATAL_ERROR "Missing retained coverage receipt. Run tools/build_online.ps1.")
        endif()
        file(READ "${_static_dir}/retained_coverage.json" _receipt)
        string(JSON _units GET "${_receipt}" translation_units)
        string(JSON _entries GET "${_receipt}" manifest_entries)
        string(JSON _dlls GET "${_receipt}" dlls)
        string(JSON _file_count LENGTH "${_receipt}" files)
        string(JSON _native_changes GET "${_receipt}" native_code_changes)
        string(JSON _current_dispatcher GET "${_receipt}" dispatcher_regenerated)
        if(NOT _units EQUAL 2086 OR NOT _entries EQUAL 4748 OR NOT _dlls EQUAL 2219 OR NOT _file_count EQUAL 2087)
            message(FATAL_ERROR "Incomplete retained static coverage.")
        endif()
        if(_native_changes OR NOT _current_dispatcher)
            message(FATAL_ERROR "Expected preserved native bodies and a current dispatcher.")
        endif()
        math(EXPR _last "${_file_count} - 1")
        foreach(_index RANGE 0 ${_last})
            string(JSON _file GET "${_receipt}" files ${_index} file)
            string(JSON _expected_hash GET "${_receipt}" files ${_index} sha256)
            if(NOT _file MATCHES "^overlays_static(_[0-9][0-9][0-9][0-9])?[.]c$")
                message(FATAL_ERROR "Invalid retained source name: ${_file}")
            endif()
            file(SHA256 "${_static_dir}/${_file}" _actual_hash)
            if(NOT _actual_hash STREQUAL _expected_hash)
                message(FATAL_ERROR "Retained source changed: ${_file}. Re-run preparation.")
            endif()
        endforeach()
        file(GLOB _retained_units "${_static_dir}/overlays_static_[0-9][0-9][0-9][0-9].c")
        list(LENGTH _retained_units _actual_units)
        if(NOT _actual_units EQUAL 2086)
            message(FATAL_ERROR "Unexpected retained source set (${_actual_units} units).")
        endif()
        set_source_files_properties(${_retained_units} PROPERTIES COMPILE_DEFINITIONS "PSX_NO_DEBUG_TOOLS=1")
        message(STATUS "Retained static coverage verified: 2219 DLLs, 2086 C units, 4748 manifest entries")
        list(APPEND _overlay_args GAME_OVERLAY_STATIC_C "${_static_dir}/overlays_static.c")
    endif()
endif()

include("${PSXRECOMP_ROOT}/runtime/runtime.cmake")
if(PSX_NETPLAY AND (NOT PSXRECOMP_HAS_RECOMP_NET OR NOT PSXRECOMP_HAS_RBENGINE OR NOT PSXRECOMP_HAS_LOBBY_CLIENT))
    message(FATAL_ERROR "Online requested but the complete transport, rollback and lobby stack is unavailable.")
endif()
# PGXP: compile the PGXP hooks into the one runtime. Without them the PGXP Precision mod
# corrects only some vertices of a mesh, and the mixed triangles open cracks in the fighters.
# The mod stays optional; this only changes what it can track when it is on.
psxrecomp_add_game_runtime(psx-runtime
    PGXP
    GEN_MARKER "${_dispatch}"
    GEN_FULL_GLOB "${_generated}/SLUS_005.48_full_*.c"
    GEN_FULL_FALLBACK "${_generated}/SLUS_005.48_full.c"
    VERSION_FILE "${CMAKE_CURRENT_SOURCE_DIR}/VERSION"
    MAX_PLAYERS 2
    DEBUG_PORT 4531
    WINDOW_TITLE "Ex Plus Alpha"
    EXE_NAME "exPlusAlpha"
    APP_ICON "${PSX_APP_ICON}"
    DEFAULT_GAME_CONFIG_PATH "game.toml"
    PRELOADED_MODS_DIR "${CMAKE_CURRENT_SOURCE_DIR}/mods/preloaded"
    NETPLAY_LOBBY_URL "${PSX_NET_LOBBY_DEFAULT_URL}"
    ${_overlay_args}
    CODEGEN_SETUP_SOURCES "${CMAKE_CURRENT_SOURCE_DIR}/codegen_setup.c"
    # No texture pack is provided for this title; keep the framework support available.
    EXCLUDE_BUILTIN_MODS psx.enhancement.hd-textures
)
set_target_properties(psx-runtime PROPERTIES ENABLE_EXPORTS TRUE WIN32_EXECUTABLE TRUE)
target_sources(psx-runtime PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/player_nameplates/player_nameplates.cpp"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/random_stages/random_stages.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/extra_characters.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/ex2/ex2_fighter.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/ex2/ex2_side.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/ex2/ex2_texture.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/hayate/hayate_model.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/hayate/hayate_moves.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/hayate/hayate_voice.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/hayate/hayate_effects.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/blanka/blanka_model.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/blanka/blanka_moves.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/blanka/blanka_voice.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/blanka/blanka_effects.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/kairi/kairi_model.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/kairi/kairi_moves.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/kairi/kairi_voice.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/kairi/kairi_hands.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/fighter_names/fighter_names.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/select_faces/select_faces.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/command_list/command_list.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/sagat/sagat_model.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/sagat/sagat_moves.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/sagat/sagat_voice.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/extra_characters/evil_sakura/evil_sakura.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/costume_textures/costume_texture.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/costume_textures/costume_textures.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/character_patches/character_patches.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/character_patches/ex2_patch.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/character_patches/ex2_fighters.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/character_patches/chunli_patch.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/character_patches/secret_speed.c"
                                   "${CMAKE_CURRENT_SOURCE_DIR}/extra_mods/character_patches/allen_fist.c")
# The retained set is linked with --export-all-symbols. The AOT set has far more
# symbols than a PE export table holds (ld: "export ordinal too large"), and the
# build runs with overlay_cache = false, so nothing loads a DLL that imports them;
# explicit dllexport symbols still export.
if(MINGW AND NOT PSX_OVERLAY_SOURCE STREQUAL "aot")
    target_link_options(psx-runtime PRIVATE "-Wl,--export-all-symbols")
endif()
add_custom_command(TARGET psx-runtime POST_BUILD
    COMMAND ${CMAKE_COMMAND} -E copy_if_different
        "${CMAKE_CURRENT_SOURCE_DIR}/game.toml" "$<TARGET_FILE_DIR:psx-runtime>/game.toml"
    COMMAND ${CMAKE_COMMAND} -E copy_if_different
        "${CMAKE_CURRENT_SOURCE_DIR}/../gameFiles/img/sfexp.png" "$<TARGET_FILE_DIR:psx-runtime>/assets/bezel.png"
)
