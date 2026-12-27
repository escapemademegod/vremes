#!/usr/bin/env python3
"""Apply the second-stage ArxCoop breakables and RT-options integration to pinned b7."""
from pathlib import Path
import argparse
import re
import shutil

ap = argparse.ArgumentParser()
ap.add_argument("--b7", required=True)
ap.add_argument("--coop", required=True)
args = ap.parse_args()
b7 = Path(args.b7)
coop = Path(args.coop)

def edit(path, old, new, count=1):
    p = b7 / path
    s = p.read_text()
    n = s.count(old)
    if n != count:
        raise SystemExit(f"{path}: expected {count} matches, got {n}: {old[:100]!r}")
    p.write_text(s.replace(old, new, count))

def ensure_after(path, anchor, addition):
    p = b7 / path
    s = p.read_text()
    if addition.strip() in s:
        return
    n = s.count(anchor)
    if n != 1:
        raise SystemExit(f"{path}: expected unique insertion anchor, got {n}: {anchor[:100]!r}")
    p.write_text(s.replace(anchor, anchor + addition, 1))

def ensure_include(path, include, after):
    p = b7 / path
    s = p.read_text()
    if include in s:
        return
    if after not in s:
        raise SystemExit(f"{path}: include anchor missing: {after}")
    p.write_text(s.replace(after, after + "\n" + include, 1))

# --- Breakable objects: ArxCoop Debris only. Do not import LooseObjects or mirror state. ---
for name in ("Debris.cpp", "Debris.h"):
    src = coop / "src/physics" / name
    if not src.is_file():
        raise SystemExit(f"ARXCOOP_BREAKABLE_SOURCE_MISSING={src}")
    shutil.copy2(src, b7 / "src/physics" / name)

p = b7 / "src/physics/Debris.cpp"
s = p.read_text()
s = s.replace('#include "physics/Debris.h"\n', '#include "physics/Debris.h"\n\n#include "Configure.h"\n', 1)
s = s.replace('#include "physics/PhysicsInternal.h"', '#include "physics/JoltWorld.h"\n#include "physics/PhysicsWorld.h"', 1)
s = s.replace("LayerMoving", "Layers::Moving")
s = s.replace("Layers::Moving", "detail::Layers::Moving")
s = s.replace("makeUserData(KindDebris, io.index().handleData())", "bodyUserData(BodyKind::Debris, io.index())")
s = s.replace("bodyUserData(BodyKind::Debris, io.index())", "detail::bodyUserData(detail::BodyKind::Debris, io.index())")
s = re.sub(r"(?<![\w:])toJolt\(", "detail::toJolt(", s)
s = re.sub(r"(?<![\w:])fromJolt\(", "detail::fromJolt(", s)
# Adapt the ArxCoop PhysicsInternal API to b7's one existing Jolt world.
anchor = "namespace {\n"
helper = """namespace {

JPH::PhysicsSystem * system() {
	return isPhysicsWorldReady() ? &detail::system() : nullptr;
}

JPH::Vec3 toJoltDirection(const Vec3f & direction) {
	return JPH::Vec3(direction.x, direction.y, direction.z);
}
"""
if "JPH::PhysicsSystem * system()" not in s:
    if s.count(anchor) != 1:
        raise SystemExit("DEBRIS_ANONYMOUS_NAMESPACE_ANCHOR")
    s = s.replace(anchor, helper, 1)
p.write_text(s)
if "PhysicsInternal.h" in p.read_text() or "KindDebris" in p.read_text() or "LayerMoving" in p.read_text():
    raise SystemExit("DEBRIS_INTERNAL_API_ADAPTATION_INCOMPLETE")
# Keep detached pieces on the floor until level unload; no short timed cleanup.
p = b7 / "src/physics/Debris.cpp"
s = p.read_text()
s = s.replace("constexpr GameDuration RestBeforeRemoval = 40s;   // pieces lying still this long are removed",
              "constexpr GameDuration RestBeforeRemoval = GameDuration::max(); // pieces persist until level unload")
s = s.replace("constexpr GameDuration MaxLifetime = 180s;        // ... or after this in any case",
              "constexpr GameDuration MaxLifetime = GameDuration::max(); // no timed cleanup")
s = s.replace("""\t// (also on a machine that mirrors the physics of another - a co-op client: the pieces are
\t// cosmetic and everyone breaks them on their own, like the cloths)""",
              "\t// Breakable pieces are generated locally from the fixed object's break animation.")
s = s.replace('if(name.find("break") == std::string::npos || isShattered(io)) {',
              'if((name.find("break") == std::string::npos && name.find("shatter") == std::string::npos && name.find("fracture") == std::string::npos) || isShattered(io)) {')
p.write_text(s)
if "GameDuration::max()" not in s or "name.find(\"fracture\")" not in s:
    raise SystemExit("DEBRIS_PERSISTENCE_OR_ANIMATION_MATCH_FAILED")


# Add body kinds without duplicating the Cloth enum installed by the first-stage workflow.
p = b7 / "src/physics/JoltWorld.h"
s = p.read_text()
if "Cloth = 10" not in s:
    s, n = re.subn(r"(\tWeapon = 9,[^\n]*\n)", r"\1\tCloth = 10,      // Soft-body cloth\n", s, count=1)
    if n != 1:
        raise SystemExit("JOLTWORLD_WEAPON_ENUM_ANCHOR")
if "Debris = 11" not in s:
    s, n = re.subn(r"(\tCloth = 10,[^\n]*\n)", r"\1\tDebris = 11,     // A piece of a broken fixed object\n", s, count=1)
    if n != 1:
        raise SystemExit("JOLTWORLD_CLOTH_ENUM_ANCHOR")
p.write_text(s)

# Compile Debris in the regular physics source list and with the Jolt package's exact flags.
edit("CMakeLists.txt",
     "\tsrc/physics/Cloth.cpp\n)",
     "\tsrc/physics/Cloth.cpp\n\tsrc/physics/Debris.cpp\n)", 1)
edit("CMakeLists.txt",
     "src/physics/Ragdoll.cpp src/physics/Cloth.cpp)",
     "src/physics/Ragdoll.cpp src/physics/Cloth.cpp src/physics/Debris.cpp)", 1)

ensure_after("CMakeLists.txt",
             "\tsrc/physics/Debris.cpp\n)",
             "\nset_source_files_properties(src/physics/Cloth.cpp src/physics/Debris.cpp PROPERTIES ARX_SEPARATE_UNIT 1)\n")

# Break animation -> physical pieces; detached fragments keep their copied mesh.
ensure_include("src/script/ScriptedAnimation.cpp", '#include "physics/Debris.h"', '#include "game/EntityManager.h"')
ensure_after("src/script/ScriptedAnimation.cpp",
             "\t\tsetNextAnim(iot, iot->anims[num], layer, loop, nointerpol);\n",
             "\t\tif(!loop && (iot->ioflags & IO_FIX)) {\n"
             "\t\t\tphysics::onBreakAnimation(*iot, iot->anims[num]->path);\n"
             "\t\t}\n")

ensure_include("src/game/Entity.cpp", '#include "physics/Debris.h"', '#include "game/Entity.h"')
ensure_after("src/game/Entity.cpp",
             "Entity::~Entity() {\n",
             "\t// Preserve broken pieces before the entity's mesh is destroyed.\n"
             "\tphysics::detachDebris(*this);\n\n")

ensure_include("src/animation/AnimationRender.cpp", '#include "physics/Debris.h"', '#include "physics/Ragdoll.h"')
edit("src/animation/AnimationRender.cpp",
     """\tif(io && (io->ioflags & IO_NPC)) {
\t\tphysics::applyRagdollPose(*io, *eobj->m_skeleton);
\t}
""",
     """\tif(io) {
\t\tif(io->ioflags & IO_NPC) {
\t\t\tphysics::applyRagdollPose(*io, *eobj->m_skeleton);
\t\t} else {
\t\t\tphysics::applyDebrisPose(*io, *eobj->m_skeleton);
\t\t}
\t}
""")
ensure_after("src/animation/AnimationRender.cpp",
             "void EERIEDrawAnimQuatRender(EERIE_3DOBJ * eobj, const Vec3f & pos, Entity * io, float invisibility) {\n",
             "")
# Draw detached debris with the same model transform/render path as animated entities.
draw_fn = """// Draw a detached broken object whose bone transforms are driven by Jolt bodies.
void DrawDetachedObject(EERIE_3DOBJ * eobj, const Vec3f & pos) {
	if(!eobj || !eobj->m_skeleton || !Cedric_IO_Visible(pos)) {
		return;
	}
	Cedric_TransformVerts(eobj);
	DrawEERIEInter_ViewProjectTransform(eobj);
	Cedric_AnimateDrawEntityRender(eobj, pos, nullptr, 0.f);
}

"""
p = b7 / "src/animation/AnimationRender.cpp"
s = p.read_text()
if "void DrawDetachedObject(" not in s:
    anchor = "void EERIEDrawAnimQuatRender(EERIE_3DOBJ * eobj, const Vec3f & pos, Entity * io, float invisibility) {\n"
    if s.count(anchor) != 1:
        raise SystemExit("ANIMATION_RENDER_DRAW_ANCHOR")
    s = s.replace(anchor, draw_fn + anchor, 1)
    p.write_text(s)
ensure_after("src/animation/AnimationRender.h",
             "void EERIEDrawAnimQuatUpdate(EERIE_3DOBJ * eobj,\n",
             "")
# Add the declaration immediately before the render declaration.
ensure_after("src/animation/AnimationRender.h",
             "void EERIEDrawAnimQuatRender(EERIE_3DOBJ * eobj, const Vec3f & pos, Entity * io, float invisibility);\n",
             "void DrawDetachedObject(EERIE_3DOBJ * eobj, const Vec3f & pos);\n")

ensure_include("src/scene/Scene.cpp", '#include "physics/Debris.h"', '#include "scene/Scene.h"')
edit("src/scene/Scene.cpp",
     "\t\tRenderInter();",
     "\t\tphysics::renderDebris();\n\t\tRenderInter();", 1)

ensure_include("src/physics/PhysicsWorld.cpp", '#include "physics/Debris.h"', '#include "physics/Cloth.h"')
ensure_after("src/physics/PhysicsWorld.cpp",
             "\tclearCloths();\n",
             "\tclearDebris();\n")
ensure_after("src/physics/PhysicsWorld.cpp",
             "\tupdateCloths();\n",
             "\tupdateDebris();\n")

# Adapt the ArxCoop recovery timer to b7's DurationType zero constructor.
p = b7 / "src/physics/Ragdoll.cpp"
s = p.read_text()
s = s.replace("GameDuration::zero()", "GameDuration{}")
p.write_text(s)
if "GameDuration::zero()" in s:
    raise SystemExit("RAGDOLL_DURATION_ZERO_ADAPTATION_FAILED")

# --- Persistent Mood / volumetric light controls. ---
p = b7 / "src/core/Config.h"
s = p.read_text()
if "float volumetricLight" not in s:
    if "\t\tfloat rayGroundFog;\n" not in s:
        raise SystemExit("CONFIG_RAY_GROUND_FOG_FIELD_MISSING")
    addition = "\t\tfloat volumetricLight = 1.f;\n"
    if "float darkness" not in s:
        addition += "\t\tfloat darkness = 0.f;\n"
    s = s.replace("\t\tfloat rayGroundFog;\n", "\t\tfloat rayGroundFog;\n" + addition, 1)
    p.write_text(s)

p = b7 / "src/core/Config.cpp"
s = p.read_text()
if "volumetricLight = 1.f" not in s:
    s = s.replace("\trayGroundFog = 0.f,\n",
                  "\trayGroundFog = 0.f,\n\tvolumetricLight = 1.f,\n\tdarkness = 0.f,\n", 1)
if 'volumetricLight = "volumetric_light"' not in s:
    s = s.replace('\trayGroundFog = "ray_ground_fog",\n',
                  '\trayGroundFog = "ray_ground_fog",\n\tvolumetricLight = "volumetric_light",\n\tdarkness = "darkness",\n', 1)
if 'volumetricLight = "volumetric_light"' not in s or 'darkness = "darkness"' not in s:
    raise SystemExit("CONFIG_MOOD_KEY_MAPPING_MISSING")
if "writer.writeKey(Key::volumetricLight" not in s:
    s = s.replace("\twriter.writeKey(Key::rayGroundFog, video.rayGroundFog);\n",
                  "\twriter.writeKey(Key::rayGroundFog, video.rayGroundFog);\n"
                  "\twriter.writeKey(Key::volumetricLight, video.volumetricLight);\n"
                  "\twriter.writeKey(Key::darkness, video.darkness);\n", 1)
if "video.volumetricLight = glm::clamp" not in s:
    s = s.replace("\tvideo.rayGroundFog = glm::clamp(rayGroundFog, 0.f, 1.f);\n",
                  "\tvideo.rayGroundFog = glm::clamp(rayGroundFog, 0.f, 1.f);\n"
                  "\tfloat volumetricLight = reader.getKey(Section::Video, Key::volumetricLight, Default::volumetricLight);\n"
                  "\tvideo.volumetricLight = glm::clamp(volumetricLight, 0.f, 2.f);\n"
                  "\tfloat darkness = reader.getKey(Section::Video, Key::darkness, Default::darkness);\n"
                  "\tvideo.darkness = glm::clamp(darkness, 0.f, 1.f);\n", 1)
p.write_text(s)
if "Key::darkness" not in s or "Key::volumetricLight" not in s:
    raise SystemExit("CONFIG_MOOD_PERSISTENCE_FAILED")

# Ground haze is a separate control from volumetric light shafts.
p = b7 / "src/graphics/opengl/GLPostProcess.h"
s = p.read_text()
if "float groundFog" not in s:
    s = s.replace("\t\tfloat volumetricLight = 1.f; //!< strength of the light scattered by the haze\n",
                  "\t\tfloat volumetricLight = 1.f; //!< strength of the light scattered by the haze\n"
                  "\t\tfloat groundFog = 0.f; //!< extra haze for downward-facing / floor-level view rays\n", 1)
if "m_uVolumeGroundFog" not in s:
    s = s.replace("\tGLint m_uVolumeLightScale;\n", "\tGLint m_uVolumeLightScale;\n\tGLint m_uVolumeGroundFog;\n", 1)
p.write_text(s)

p = b7 / "src/graphics/opengl/GLPostProcess.cpp"
s = p.read_text()
if "m_uVolumeGroundFog(-1)" not in s:
    s = s.replace("\t, m_uVolumeLightScale(-1)\n", "\t, m_uVolumeLightScale(-1)\n\t, m_uVolumeGroundFog(-1)\n", 1)
p.write_text(s)

p = b7 / "src/graphics/opengl/GLPostProcess.cpp"
s = p.read_text()
if "m_uVolumeGroundFog = glGetUniformLocation" not in s:
    s = s.replace("\tm_uVolumeLightScale = glGetUniformLocation(m_volumeProgram, \"u_lightScale\");\n",
                  "\tm_uVolumeLightScale = glGetUniformLocation(m_volumeProgram, \"u_lightScale\");\n"
                  "\tm_uVolumeGroundFog = glGetUniformLocation(m_volumeProgram, \"u_groundFog\");\n", 1)
if "glUniform1f(m_uVolumeGroundFog" not in s:
    s = s.replace("\t\tglUniform1f(m_uVolumeLightScale, m_settings.volumetricLight);\n",
                  "\t\tglUniform1f(m_uVolumeLightScale, m_settings.volumetricLight);\n"
                  "\t\tglUniform1f(m_uVolumeGroundFog, m_settings.groundFog);\n", 1)
p.write_text(s)

p = b7 / "src/graphics/opengl/GLShaderSources.h"
s = p.read_text()
if "uniform float u_groundFog;" not in s:
    s = s.replace("uniform float u_lightScale; // strength of the light scattered by the haze (the shafts and their shadows)\n",
                  "uniform float u_lightScale; // strength of the light scattered by the haze (the shafts and their shadows)\n"
                  "uniform float u_groundFog; // extra haze for downward-facing view rays, 0..1\n", 1)
if "groundFogFactor" not in s:
    s = s.replace("float rho = density(p) * (1.0 - smoothstep(MaxRange * RangeFade, MaxRange, t * dirLength));\n",
                  "float rho = density(p) * (1.0 - smoothstep(MaxRange * RangeFade, MaxRange, t * dirLength));\n"
                  "\t\t// A controllable floor-haze contribution, weighted by the downward view direction.\n"
                  "\t\tfloat groundFogFactor = smoothstep(-0.05, 0.75, dir.y);\n"
                  "\t\trho *= 1.0 + u_groundFog * 1.5 * groundFogFactor;\n", 1)
p.write_text(s)

# --- Minimal, self-contained RT options page in the existing b7 menu. ---
p = b7 / "src/gui/widget/Widget.h"
s = p.read_text()
if "Page_OptionsRT" not in s:
    s = s.replace("\tPage_OptionsPhysics,\n", "\tPage_OptionsPhysics,\n\tPage_OptionsRT,\n", 1)
p.write_text(s)

main = b7 / "src/gui/MainMenu.cpp"
s = main.read_text()
if '#include <cmath>' not in s:
    s = s.replace('#include <algorithm>\n', '#include <algorithm>\n#include <cmath>\n', 1)
if "class RTOptionsMenuPage final" not in s:
    page = r'''
class RTOptionsMenuPage final : public MenuPage {

	CycleTextWidget * m_preset = nullptr;
	CycleTextWidget * m_mood = nullptr;
	CycleTextWidget * m_haze = nullptr;
	CycleTextWidget * m_rayMode = nullptr;
	SliderWidget * m_lightShafts = nullptr;
	SliderWidget * m_rayReflections = nullptr;
	SliderWidget * m_rayGI = nullptr;
	SliderWidget * m_rayGroundFog = nullptr;

	static constexpr float PresetValues[5][4] = {
		{ 0.f, 0.f, 0.f, 0.f },
		{ 0.35f, 0.f, 0.25f, 0.10f },
		{ 0.55f, 0.20f, 0.45f, 0.25f },
		{ 0.80f, 0.50f, 0.70f, 0.50f },
		{ 1.f, 1.f, 1.f, 1.f }
	};

	static int detectPreset() {
		for(int i = 0; i < 5; i++) {
			const float * v = PresetValues[i];
			if(std::abs(config.video.rayReflections - v[0]) < 0.001f
			   && std::abs(config.video.rayGI - v[1]) < 0.001f
			   && std::abs(config.video.rayVolume - v[2]) < 0.001f
			   && std::abs(config.video.rayGroundFog - v[3]) < 0.001f
			   && config.video.raytracing == (i == 0 ? 0 : 1)) {
				return i;
			}
		}
		return 5; // Custom
	}

	static void apply() {
		GRenderer->applyGraphicsConfig();
	}

	static void applyPreset(int preset) {
		if(preset < 0 || preset > 4) {
			return;
		}
		const float * v = PresetValues[preset];
		config.video.rayReflections = v[0];
		config.video.rayGI = v[1];
		config.video.rayVolume = v[2];
		config.video.rayGroundFog = v[3];
		config.video.raytracing = preset == 0 ? 0 : 1; // the separate Ray tracing selector controls shadows
		config.video.pipeline = preset == 0 ? "fixed" : "auto";
		config.video.postprocess = preset != 0;
		apply();
	}

public:

	RTOptionsMenuPage() : MenuPage(Page_OptionsRT) { }

	void init() override {
		reserveBottom();

		{
			auto cycle = std::make_unique<CycleTextWidget>(sliderSize(), hFontMenu,
			                                               getLocalised("system_menus_options_rt_preset", "RT quality preset"));
			cycle->addEntry("Off");
			cycle->addEntry("Low");
			cycle->addEntry("Medium");
			cycle->addEntry("High");
			cycle->addEntry("Ultra");
			cycle->addEntry("Custom");
			int preset = detectPreset();
			cycle->setValue(preset);
			if(preset == 0) applyPreset(0);
			cycle->valueChanged = [this](int pos, std::string_view) {
				if(pos < 5) {
					applyPreset(pos);
					refresh();
				}
			};
			m_preset = cycle.get();
			addCenter(std::move(cycle));
		}

		{
			auto cycle = std::make_unique<CycleTextWidget>(sliderSize(), hFontMenu,
			                                               getLocalised("system_menus_options_rt_mood", "Mood"));
			cycle->addEntry("Normal");
			cycle->addEntry("Dark");
			cycle->addEntry("Pitch dark");
			cycle->setValue(std::clamp(int(config.video.darkness * 2.f + 0.5f), 0, 2));
			cycle->valueChanged = [](int pos, std::string_view) {
				config.video.darkness = float(std::clamp(pos, 0, 2)) * 0.5f;
				if(config.video.darkness > 0.f) {
					config.video.pipeline = "auto";
					config.video.postprocess = true;
				} else if(detectPreset() == 0) {
					config.video.pipeline = "fixed";
					config.video.postprocess = false;
				} else {
					config.video.postprocess = true;
				}
				apply();
			};
			m_mood = cycle.get();
			addCenter(std::move(cycle));
		}

		{
			auto cycle = std::make_unique<CycleTextWidget>(sliderSize(), hFontMenu,
			                                               getLocalised("system_menus_options_rt_haze", "Volumetric haze"));
			cycle->addEntry("Off");
			cycle->addEntry("Light");
			cycle->addEntry("Dense");
			cycle->addEntry("Thick");
			cycle->setValue(config.video.rayVolume >= 0.85f ? 3 : config.video.rayVolume >= 0.55f ? 2
			               : config.video.rayVolume > 0.f ? 1 : 0);
			cycle->valueChanged = [this](int pos, std::string_view) {
				const float density[] = { 0.f, 0.33f, 0.66f, 1.f };
				config.video.rayVolume = density[std::clamp(pos, 0, 3)];
				config.video.postprocess = true;
				apply();
				refresh();
			};
			m_haze = cycle.get();
			addCenter(std::move(cycle));
		}

		{
			auto slider = std::make_unique<SliderWidget>(sliderSize(), hFontMenu,
			                                             getLocalised("system_menus_options_rt_light_shafts", "Light shafts"));
			slider->setValue(std::clamp(int(config.video.volumetricLight * 5.f + 0.5f), 0, 10));
			slider->valueChanged = [](int value) {
				config.video.volumetricLight = float(value) * 0.2f;
				apply();
			};
			m_lightShafts = slider.get();
			addCenter(std::move(slider));
		}

		{
			auto cycle = std::make_unique<CycleTextWidget>(sliderSize(), hFontMenu,
			                                               getLocalised("system_menus_options_rt_raytracing", "Ray tracing"));
			cycle->addEntry("Off");
			cycle->addEntry("Reflections");
			cycle->addEntry("Reflections + shadows");
			cycle->setValue(std::clamp(config.video.raytracing, 0, 2));
			cycle->valueChanged = [this](int pos, std::string_view) {
				config.video.raytracing = std::clamp(pos, 0, 2);
				if(pos > 0) {
					config.video.pipeline = "auto";
					config.video.postprocess = true;
				}
				apply();
				refresh();
			};
			m_rayMode = cycle.get();
			addCenter(std::move(cycle));
		}

		auto addRtSlider = [this](std::string_view label, float & value, SliderWidget *& member) {
			auto slider = std::make_unique<SliderWidget>(sliderSize(), hFontMenu, label);
			slider->setValue(std::clamp(int(value * 10.f + 0.5f), 0, 10));
			float * valuePtr = &value;
			slider->valueChanged = [this, valuePtr](int pos) {
				*valuePtr = float(std::clamp(pos, 0, 10)) * 0.1f;
				if(m_preset) m_preset->setValue(5);
				apply();
			};
			member = slider.get();
			addCenter(std::move(slider));
		};
		addRtSlider(getLocalised("system_menus_options_rt_reflections", "Ray reflections"), config.video.rayReflections, m_rayReflections);
		addRtSlider(getLocalised("system_menus_options_rt_gi", "Ray GI"), config.video.rayGI, m_rayGI);
		addRtSlider(getLocalised("system_menus_options_rt_ground_fog", "Ray ground fog"), config.video.rayGroundFog, m_rayGroundFog);

		addBackButton(Page_Options);
		refresh();
	}

	void focus() override {
		MenuPage::focus();
		refresh();
	}

private:

	void refresh() {
		if(m_preset) m_preset->setValue(detectPreset());
		if(m_mood) m_mood->setValue(std::clamp(int(config.video.darkness * 2.f + 0.5f), 0, 2));
		if(m_haze) m_haze->setValue(config.video.rayVolume >= 0.85f ? 3 : config.video.rayVolume >= 0.55f ? 2 : config.video.rayVolume > 0.f ? 1 : 0);
		if(m_lightShafts) m_lightShafts->setValue(std::clamp(int(config.video.volumetricLight * 5.f + 0.5f), 0, 10));
		if(m_rayMode) m_rayMode->setValue(std::clamp(config.video.raytracing, 0, 2));
		if(m_rayReflections) m_rayReflections->setValue(std::clamp(int(config.video.rayReflections * 10.f + 0.5f), 0, 10));
		if(m_rayGI) m_rayGI->setValue(std::clamp(int(config.video.rayGI * 10.f + 0.5f), 0, 10));
		if(m_rayGroundFog) m_rayGroundFog->setValue(std::clamp(int(config.video.rayGroundFog * 10.f + 0.5f), 0, 10));
		bool rt = config.video.raytracing > 0;
		if(m_rayReflections) m_rayReflections->setEnabled(rt);
		if(m_rayGI) m_rayGI->setEnabled(rt);
		if(m_rayGroundFog) m_rayGroundFog->setEnabled(config.video.rayVolume > 0.f);
	}

};

'''
    # Off restores the original fixed-function path; Mood and RT mode may
    # independently enable the shader path when their own controls require it.
    if 'config.video.pipeline = preset == 0 ? "fixed" : "auto";' not in page:
        raise SystemExit("RT_OPTIONS_PRESET_PIPELINE_CONTROL_MISSING")
    if 'if(config.video.darkness > 0.f)' not in page or 'config.video.pipeline = "auto";' not in page:
        raise SystemExit("RT_OPTIONS_MOOD_PIPELINE_OVERRIDE_MISSING")
    if 'if(pos > 0)' not in page or 'config.video.postprocess = true;' not in page:
        raise SystemExit("RT_OPTIONS_RAY_MODE_PIPELINE_OVERRIDE_MISSING")
    page = page.replace(
        'config.video.raytracing = preset == 0 ? 0 : 1; // the separate Ray tracing selector controls shadows\n',
        'config.video.raytracing = preset == 0 ? 0 : 1; // the separate Ray tracing selector controls shadows\n\t\tif(preset == 0) config.video.volumetricLight = 0.f;\n')
    page = page.replace(
        '&& config.video.raytracing == (i == 0 ? 0 : 1)) {',
        '&& config.video.raytracing == (i == 0 ? 0 : 1)\n\t\t\t   && (i != 0 || config.video.volumetricLight < 0.001f)) {')
    page = page.replace(
        'if(m_mood) m_mood->setValue(std::clamp(int(config.video.darkness * 2.f + 0.5f), 0, 2));',
        'if(m_mood) { m_mood->setValue(std::clamp(int(config.video.darkness * 2.f + 0.5f), 0, 2)); m_mood->setEnabled(config.video.postprocess); }')
    page = page.replace(
        'if(m_haze) m_haze->setValue(config.video.rayVolume >= 0.85f ? 3 : config.video.rayVolume >= 0.55f ? 2 : config.video.rayVolume > 0.f ? 1 : 0);',
        'if(m_haze) { m_haze->setValue(config.video.rayVolume >= 0.85f ? 3 : config.video.rayVolume >= 0.55f ? 2 : config.video.rayVolume > 0.f ? 1 : 0); m_haze->setEnabled(config.video.postprocess); }')
    page = page.replace(
        'if(m_lightShafts) m_lightShafts->setValue(std::clamp(int(config.video.volumetricLight * 5.f + 0.5f), 0, 10));',
        'if(m_lightShafts) { m_lightShafts->setValue(std::clamp(int(config.video.volumetricLight * 5.f + 0.5f), 0, 10)); m_lightShafts->setEnabled(config.video.postprocess); }')
    page = page.replace(
        'slider->valueChanged = [](int value) {\n\t\t\t\tconfig.video.volumetricLight = float(value) * 0.2f;\n\t\t\t\tapply();\n\t\t\t};',
        'slider->valueChanged = [this](int value) {\n\t\t\t\tconfig.video.volumetricLight = float(value) * 0.2f;\n\t\t\t\tapply();\n\t\t\t\trefresh();\n\t\t\t};')
    page = page.replace(
        'if(m_rayGroundFog) m_rayGroundFog->setEnabled(config.video.rayVolume > 0.f);',
        'if(m_rayGroundFog) m_rayGroundFog->setEnabled(config.video.postprocess && config.video.rayVolume > 0.f);')
    if 'config.video.pipeline = preset == 0 ? "fixed" : "auto";' not in page:
        raise SystemExit("RT_OPTIONS_PRESET_PIPELINE_CONTROL_MISSING")
    if 'if(config.video.darkness > 0.f)' not in page or 'config.video.pipeline = "auto";' not in page:
        raise SystemExit("RT_OPTIONS_MOOD_PIPELINE_OVERRIDE_MISSING")
    if 'if(pos > 0)' not in page or 'config.video.postprocess = true;' not in page:
        raise SystemExit("RT_OPTIONS_RAY_MODE_PIPELINE_OVERRIDE_MISSING")
    if 'm_mood->setEnabled(config.video.postprocess)' not in page or 'm_haze->setEnabled(config.video.postprocess)' not in page:
        raise SystemExit("RT_OPTIONS_POSTPROCESS_GATING_MISSING")
    marker = "class LocalizationMenuPage final : public MenuPage {"
    if s.count(marker) != 1:
        raise SystemExit("MAINMENU_LOCALIZATION_PAGE_ANCHOR")
    s = s.replace(marker, page + marker, 1)
    # Add Options RT navigation link before the existing VR/physics options.
    anchor = """\t\t#if ARX_HAVE_OPENXR
\t\t{
\t\t\tauto txt = std::make_unique<TextWidget>(hFontMenu, getLocalised("system_menus_options_vr", "VR settings"));"""
    link = """\t\t{
\t\t\tauto txt = std::make_unique<TextWidget>(hFontMenu, getLocalised("system_menus_options_rt", "Options RT"));
\t\t\ttxt->setTargetPage(Page_OptionsRT);
\t\t\taddCenter(std::move(txt));
\t\t}

"""
    if anchor not in s:
        raise SystemExit("MAINMENU_OPTIONS_LINK_ANCHOR")
    s = s.replace(anchor, link + anchor, 1)
    # Register the page.
    anchor = "\tm_window->add(std::make_unique<RenderOptionsMenuPage>());\n"
    if "std::make_unique<RTOptionsMenuPage>()" not in s:
        if s.count(anchor) != 1:
            raise SystemExit("MAINMENU_PAGE_REGISTRATION_ANCHOR")
        s = s.replace(anchor, anchor + "\tm_window->add(std::make_unique<RTOptionsMenuPage>());\n", 1)
    main.write_text(s)

# --- Renderer wiring: independent sliders drive actual RT / postprocess paths. ---
p = b7 / "src/graphics/opengl/OpenGLRenderer.cpp"
s = p.read_text()
if "const int rayMode =" not in s:
    s = s.replace("\tm_shaders->setRayTracing(config.video.raytracing);\n",
                  "\tint rayMode = config.video.raytracing;\n"
                  "\tif(rayMode > 0 && config.video.rayGI > 0.f) {\n"
                  "\t\trayMode = std::max(rayMode, 3); // the traced G-buffer enables indirect light\n"
                  "\t}\n"
                  "\tm_shaders->setRayTracing(rayMode);\n", 1)
s = s.replace("m_post->settings().volumetricLight = config.video.rayGroundFog;",
              "m_post->settings().volumetricLight = config.video.volumetricLight;\n"
              "\t\t\tm_post->settings().groundFog = config.video.rayGroundFog;", 1)
s = s.replace("m_post->settings().bounce = config.video.raytracingBounce;",
              "m_post->settings().bounce = config.video.raytracingBounce * config.video.rayGI;", 1)
s = s.replace("m_reflect->setTraced(config.video.raytracing > 0, config.video.raytracing > 1, config.video.postDebug == \"rt\");",
              "m_reflect->setTraced(config.video.raytracing > 0, config.video.raytracing > 1, config.video.postDebug == \"rt\");", 1)
s = s.replace("m_reflect->setStrength(config.video.reflections);",
              "m_reflect->setStrength(config.video.reflections * (rayMode > 0 ? config.video.rayReflections : 1.f));", 1)
p.write_text(s)

# Ensure the RT options UI, settings persistence and physics integration are all present.
checks = {
    "Debris.cpp": (b7 / "src/physics/Debris.cpp").is_file(),
    "Debris.h": (b7 / "src/physics/Debris.h").is_file(),
    "break-animation-hook": "physics::onBreakAnimation" in (b7 / "src/script/ScriptedAnimation.cpp").read_text(),
    "detached-mesh-hook": "physics::detachDebris" in (b7 / "src/game/Entity.cpp").read_text(),
    "render-debris-hook": "physics::renderDebris" in (b7 / "src/scene/Scene.cpp").read_text(),
    "update-debris-hook": "updateDebris();" in (b7 / "src/physics/PhysicsWorld.cpp").read_text(),
    "rt-options-page": "class RTOptionsMenuPage final" in (b7 / "src/gui/MainMenu.cpp").read_text(),
    "rt-ground-fog-shader": "u_groundFog" in (b7 / "src/graphics/opengl/GLShaderSources.h").read_text(),
    "rt-options-labels": all(x in (b7 / "src/gui/MainMenu.cpp").read_text() for x in ["Off", "Low", "Medium", "High", "Ultra", "Normal", "Dark", "Pitch dark", "Volumetric haze", "Dense", "Thick", "Light shafts", "Reflections + shadows", "Ray reflections", "Ray GI", "Ray ground fog"]),
    "mood-independent-of-presets": "config.video.darkness" not in (b7 / "src/gui/MainMenu.cpp").read_text().split("static void applyPreset", 1)[1].split("public:", 1)[0],
    "off-selects-original-fixed-pipeline": 'config.video.pipeline = preset == 0 ? "fixed" : "auto";' in (b7 / "src/gui/MainMenu.cpp").read_text() and "if(preset == 0) applyPreset(0);" in (b7 / "src/gui/MainMenu.cpp").read_text(),
    "breakables-persist-until-level-unload": "RestBeforeRemoval = GameDuration::max()" in (b7 / "src/physics/Debris.cpp").read_text() and "MaxLifetime = GameDuration::max()" in (b7 / "src/physics/Debris.cpp").read_text(),
    "single-jolt-system": sum(p.read_text().count("JPH::PhysicsSystem system;") for p in (b7 / "src/physics").rglob("*.cpp")) == 1
       and sum(p.read_text().count("new JPH::PhysicsSystem") + p.read_text().count("make_unique<JPH::PhysicsSystem>") for p in (b7 / "src/physics").rglob("*.cpp")) == 0
}
for k,v in checks.items():
    print(f"PHASE2_{k.upper().replace('-', '_')}={'PASS' if v else 'FAIL'}")
if not all(checks.values()):
    raise SystemExit("PHASE2_INTEGRATION_CHECK_FAILED")
print("PHASE2_INTEGRATION=APPLIED")
