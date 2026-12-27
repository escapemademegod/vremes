# Unified RT/physics integration state

- Stage: OpenGL RT + breakables + RT options: Linux configure/build PASS
- b7 base: 0b7babcac0e24231b1473eb0f2868bd8881c6875
- ArxCoop source: 7a2a7a46918518de2275fa56970b60362a08127a
- arx-unified.patch SHA256: 04e8c63eed595b6237b59a2ea9bb865ea6592b46593396f626a2291ff01a73a5
- workflow run_id: 52109641651
- integration patch exit: 0
- configure exit: 0
- build exit: 0
- Overall code status: Core RT + breakables + Mood + presets + Options RT DONE at compile level; Windows/runtime NOT_VERIFIED

| Requirement | Status | Evidence / limits |
|---|---|---|
| Per-pixel lighting | DONE (compile, run 55) | OpenGL shader pipeline |
| Dynamic shadows | DONE (compile, run 55) | OpenGL shadow maps |
| Specular / SSR | DONE (compile, run 55) | GLReflect / post-process |
| Post-processing | DONE (compile, run 55) | GLPostProcess |
| Water | DONE (compile, run 55) | GLWater |
| Lava | DONE (compile, run 55) | GLLava |
| Volumetric haze + light shafts | DONE at compile level | haze density cycle and independent light-shafts slider |
| Ray-tracing code path | DONE (compile, run 55) | OpenGL RT; runtime activation NOT_VERIFIED |
| RT presets Off/Low/Medium/High/Ultra | DONE at compile level | Off selects pipeline=fixed and applyGraphicsConfig disables the shader pipeline; other presets select auto; visual equivalence still needs in-game confirmation |
| Mood Normal/Dark/Pitch dark | DONE at compile level | persistent darkness config and GLPostProcess application; presets do not change Mood |
| Options RT UI | DONE at compile level | preset, Mood, haze Off/Light/Dense/Thick, shafts, RT Off/Reflections/Reflections+shadows, rayReflections/rayGI/rayGroundFog |
| Breakables: glass cases/crypts, wooden grid, brittle walls, grave stones | DONE at compile level; save persistence NOT_DONE | debris persists until level unload; not serialized across save/load; persistence across save/load is runtime-only and requires implementation/validation |
| Cloth | DONE at compile level | Cloth.cpp/.h uses existing b7 physics::detail::system() |
| Ragdoll DeathBlow / knockdown / recovery / save-restore | DONE at compile level | b7 Ragdoll + local impulse/recovery/save sidecar; runtime NOT_VERIFIED |
| Exactly one JPH::PhysicsSystem | CHECKED BY SCRIPT | one b7 instance; Debris uses detail::system(); no second allocation |
| Old b7 non-RT features | DONE: complete Linux build/link PASS; no b7 source files deleted | no source deletions; preserved-b7-files.txt lists core game, renderer, GUI, animation and physics files; runtime NOT_VERIFIED |
| D3D11 RT | DONE (removed) | no D3D11 RT files, symbols or build-graph entries |
| Coop / mirroring | DONE (excluded) | no coop module, Puppets, SpellBar, Spray or mirroring calls |
| Windows MinGW-w64 EXE | DONE: MSYS2 UCRT64 configure/build/link + installable package PASS | ArxFatalis_Unified_RT_Windows.zip; recursive objdump -p DLL closure and bundled-only --help smoke PASS; level runtime NOT_VERIFIED |
| Runtime level / RT / Cloth / Ragdoll | NOT_VERIFIED | CI has no licensed game data or level save; Windows --help smoke is not a level test |

- Linux binary: full file is in the Actions artifact only (GitHub git-blob 100 MB limit); SHA256 and byte size are in artifacts/arx.sha256 and artifacts/arx.size, both verified by manifest.sha256
- Source cache archive: INCLUDED (2235067 bytes)
- Next step: Build the same final diff with MSYS2 UCRT64; run an EXE help smoke test. Level/RT/Cloth/Ragdoll runtime needs licensed game data not present in CI.
- Exact blocker: No Linux compile blocker. Windows MinGW-w64 build pending; CI has no game data for level/runtime/visual validation.

## Windows MSYS2 UCRT64 build
- Toolchain: single MSYS2 UCRT64 GCC/G++/binutils toolchain; all SDL2/Jolt/third-party libraries use the same UCRT64 ABI.
- Compiler: gcc.exe (Rev9, Built by MSYS2 project) 16.2.0
- SDL2 2.30.9 configure/build: 0 / 0
- Jolt 5.5.0 configure/build: 0 / 0
- Windows CMake configure exit: 0
- Windows Ninja build exit: 0
- Runtime help exit: 0; level load/RT/cloth/ragdoll runtime NOT_VERIFIED (no game data).
- Final installable Windows package: ArxFatalis_Unified_RT_Windows-52109641651; artifact_id=17976684956.
- Package ZIP SHA256: e3c3808a080eebc239b9a9bcee859a70bd7a98575ba81c107c6e3ef8f919e5ae; size_bytes=27878748.
- app/arx.exe SHA256: afc8326d191ae2901278249ae8e02bae1f98c9246f52fc84b25005a28cdf2ec6; recursive objdump -p DLL closure PASS; --help smoke used only app/ and Windows System32.
- Windows EXE: NOT_BUILT; see windows-build.log and windows-configure.log.

| Debris persistence across level reload/save-load | NOT_DONE / RUNTIME_ONLY | Current debris lifetime ends at level unload; must implement save serialization and verify load restoration in-game. |
| Legacy blur-disc shadow removal | NOT_VERIFIED / RUNTIME_ONLY | CI compile cannot prove visual removal; inspect representative outdoor/interior scenes and confirm no blob/blur-disc shadows remain. |