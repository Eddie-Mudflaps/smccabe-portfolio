"""
Gyroscopic Quantum Bloom Engine v2
Fixed and tuned for Blender 4.x (Eevee Next compatible).

Run inside Blender's Text Editor (Run Script) or:
    blender --python gyroscopic_quantum_bloom_engine_v2.py

Headline changes vs v1:
- Eevee Next compat: dead bloom code removed (bloom lives in compositor now)
- Fog material no longer sets a surface blend mode (volumetrics ignore it)
- Glass material uses surface_render_method when available, falls back to blend_method
- Cycles: volume_bounces = 0 saves a LOT of render time
- BALANCED motion blur off by default; flip to SPICY for the cinematic tax
- Volumetric fog density dropped — was the #1 render-time killer
- Camera gets a mid-flight arc keyframe instead of a dead-straight rail
- Pulsing white-hot core sphere inside the containment bubble
- Beads use seamless parametric trajectories, no more keyframe collisions
- Ring breathing actually breathes now (the in-place scale math was wrong)
- Crystal shards instance from 4 base meshes instead of N unique meshes
"""

import bpy
import math
import random
import colorsys
from mathutils import Vector

# -----------------------------
# USER KNOBS
# -----------------------------
ENGINE = "BLENDER_EEVEE_NEXT"   # "BLENDER_EEVEE_NEXT" or "CYCLES"
QUALITY = "BALANCED"            # "PREVIEW", "BALANCED", "SPICY"
FRAME_END = 360
RESOLUTION = (1920, 1080)
FPS = 30
SEED = 42
CREATE_RIGID_BODY_CENTERPIECE = True
BAKE_RIGID_BODY_TO_KEYFRAMES = False
OUTPUT_PATH = "//gyroscopic_quantum_bloom_engine_"

random.seed(SEED)

QUALITY_PRESETS = {
    "PREVIEW": {
        "rings": 72, "beads": 180, "shards": 90,
        "samples_cycles": 48, "samples_eevee": 24,
        "vol_density": 0.010, "motion_blur": False,
        "vol_samples": 16, "vol_tile": "8",
    },
    "BALANCED": {
        "rings": 108, "beads": 360, "shards": 160,
        "samples_cycles": 64, "samples_eevee": 48,
        "vol_density": 0.018, "motion_blur": False,
        "vol_samples": 24, "vol_tile": "8",
    },
    "SPICY": {
        "rings": 156, "beads": 700, "shards": 280,
        "samples_cycles": 160, "samples_eevee": 96,
        "vol_density": 0.035, "motion_blur": True,
        "vol_samples": 48, "vol_tile": "4",
    },
}
Q = QUALITY_PRESETS.get(QUALITY, QUALITY_PRESETS["BALANCED"])

# -----------------------------
# Helpers
# -----------------------------
def clear_scene():
    if bpy.context.object and bpy.context.object.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="SELECT")
    bpy.ops.object.delete()
    for block_collection in (bpy.data.meshes, bpy.data.materials, bpy.data.curves,
                              bpy.data.lights, bpy.data.cameras, bpy.data.collections,
                              bpy.data.worlds):
        for block in list(block_collection):
            if block.users == 0:
                block_collection.remove(block)


def iter_action_fcurves(action):
    """Yield fcurves from an Action across all Blender versions.

    Blender 4.4 restructured Actions into layers/strips/channelbags and removed
    the direct .fcurves attribute. This walks whichever API is present.
    """
    if action is None:
        return
    # Newer slot-based API (Blender 4.4+)
    if hasattr(action, "layers"):
        for layer in action.layers:
            for strip in layer.strips:
                if hasattr(strip, "channelbags"):
                    for cb in strip.channelbags:
                        for fc in cb.fcurves:
                            yield fc
                elif hasattr(strip, "channels"):
                    for fc in strip.channels:
                        yield fc
    # Legacy direct fcurves (Blender < 4.4)
    if hasattr(action, "fcurves"):
        try:
            for fc in action.fcurves:
                yield fc
        except (AttributeError, TypeError):
            pass


def _set_interp(obj, kind):
    if not (obj.animation_data and obj.animation_data.action):
        return
    for fc in iter_action_fcurves(obj.animation_data.action):
        for kp in fc.keyframe_points:
            kp.interpolation = kind


def set_interpolation_linear(obj):
    _set_interp(obj, "LINEAR")


def set_interpolation_bezier(obj):
    _set_interp(obj, "BEZIER")


def safe_set(socket, value):
    """Set a node input by name only if it exists (forward-compat across Blender versions)."""
    try:
        socket.default_value = value
    except Exception:
        pass


def create_emission_mat(name, color, strength=1.0, roughness=0.25):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if "Base Color" in bsdf.inputs:        safe_set(bsdf.inputs["Base Color"], (*color, 1))
        if "Emission Color" in bsdf.inputs:    safe_set(bsdf.inputs["Emission Color"], (*color, 1))
        if "Emission Strength" in bsdf.inputs: safe_set(bsdf.inputs["Emission Strength"], strength)
        if "Roughness" in bsdf.inputs:         safe_set(bsdf.inputs["Roughness"], roughness)
        if "Metallic" in bsdf.inputs:          safe_set(bsdf.inputs["Metallic"], 0.0)
    mat.diffuse_color = (*color, 1)
    return mat


def create_metal_mat(name, color, metallic=1.0, roughness=0.28):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if "Base Color" in bsdf.inputs: safe_set(bsdf.inputs["Base Color"], (*color, 1))
        if "Metallic" in bsdf.inputs:   safe_set(bsdf.inputs["Metallic"], metallic)
        if "Roughness" in bsdf.inputs:  safe_set(bsdf.inputs["Roughness"], roughness)
    mat.diffuse_color = (*color, 1)
    return mat


def create_glass_mat(name, color, alpha=0.22):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    # Eevee Next prefers surface_render_method; older Eevee uses blend_method.
    if hasattr(mat, "surface_render_method"):
        try:
            mat.surface_render_method = "BLENDED"
        except Exception:
            pass
    if hasattr(mat, "blend_method"):
        try:
            mat.blend_method = "BLEND"
        except Exception:
            pass
    if hasattr(mat, "use_screen_refraction"):
        try:
            mat.use_screen_refraction = True
        except Exception:
            pass
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf:
        if "Base Color" in bsdf.inputs:          safe_set(bsdf.inputs["Base Color"], (*color, 1))
        if "Alpha" in bsdf.inputs:               safe_set(bsdf.inputs["Alpha"], alpha)
        if "Roughness" in bsdf.inputs:           safe_set(bsdf.inputs["Roughness"], 0.05)
        if "Transmission Weight" in bsdf.inputs: safe_set(bsdf.inputs["Transmission Weight"], 0.85)
        if "IOR" in bsdf.inputs:                 safe_set(bsdf.inputs["IOR"], 1.45)
    mat.diffuse_color = (*color, alpha)
    return mat


def look_at(obj, target):
    direction = Vector(target) - obj.location
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def add_keyframed_rotation(obj, frame_start, frame_end, z_degrees=360, x_degrees=0, y_degrees=0):
    obj.keyframe_insert(data_path="rotation_euler", frame=frame_start)
    obj.rotation_euler.x += math.radians(x_degrees)
    obj.rotation_euler.y += math.radians(y_degrees)
    obj.rotation_euler.z += math.radians(z_degrees)
    obj.keyframe_insert(data_path="rotation_euler", frame=frame_end)
    set_interpolation_linear(obj)


def jitter_color(rgb, hue_jitter=0.04, val_jitter=0.10):
    """Push a color through HSV to widen the palette without changing the overall vibe."""
    h, l, s = colorsys.rgb_to_hls(*rgb)
    h = (h + random.uniform(-hue_jitter, hue_jitter)) % 1.0
    l = max(0.05, min(0.95, l + random.uniform(-val_jitter, val_jitter)))
    return colorsys.hls_to_rgb(h, l, s)


# -----------------------------
# Scene setup
# -----------------------------
clear_scene()
scene = bpy.context.scene
scene.frame_start = 1
scene.frame_end = FRAME_END
scene.render.fps = FPS
scene.render.resolution_x = RESOLUTION[0]
scene.render.resolution_y = RESOLUTION[1]
scene.render.resolution_percentage = 100
scene.render.filepath = OUTPUT_PATH
scene.render.image_settings.file_format = "PNG"

available_engines = {item.identifier for item in scene.render.bl_rna.properties["engine"].enum_items}
scene.render.engine = ENGINE if ENGINE in available_engines else "CYCLES"

if scene.render.engine == "CYCLES":
    scene.cycles.device = "GPU"
    scene.cycles.samples = Q["samples_cycles"]
    scene.cycles.use_denoising = True
    try:
        scene.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 2
    scene.cycles.glossy_bounces = 3
    scene.cycles.transmission_bounces = 4
    scene.cycles.volume_bounces = 0  # the single biggest perf win for this scene
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.render.use_motion_blur = Q["motion_blur"]
else:
    if hasattr(scene, "eevee"):
        scene.eevee.taa_render_samples = Q["samples_eevee"]
        if hasattr(scene.eevee, "use_gtao"):
            scene.eevee.use_gtao = True
        # Volumetric perf knobs (Eevee Next + legacy Eevee both partially supported)
        if hasattr(scene.eevee, "volumetric_samples"):
            scene.eevee.volumetric_samples = Q["vol_samples"]
        if hasattr(scene.eevee, "volumetric_tile_size"):
            try:
                scene.eevee.volumetric_tile_size = Q["vol_tile"]
            except Exception:
                pass
        if hasattr(scene.eevee, "volumetric_start"):
            scene.eevee.volumetric_start = 0.5
        if hasattr(scene.eevee, "volumetric_end"):
            scene.eevee.volumetric_end = 100.0
        # Legacy Eevee bloom (Eevee Next removed it; compositor glare handles it)
        if hasattr(scene.eevee, "use_bloom"):
            scene.eevee.use_bloom = True
            scene.eevee.bloom_intensity = 0.22
            scene.eevee.bloom_radius = 6.5
    scene.render.use_motion_blur = Q["motion_blur"]

scene.view_settings.view_transform = "Filmic"
scene.view_settings.look = "Medium High Contrast"
scene.view_settings.exposure = -0.25
scene.view_settings.gamma = 1.0

world = bpy.data.worlds.new("Void With Opinions")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.005, 0.006, 0.018, 1)
    bg.inputs[1].default_value = 0.02

# -----------------------------
# Materials
# -----------------------------
cyan      = create_emission_mat("reactor cyan",       (0.00, 0.72, 1.00), 3.5)
magenta   = create_emission_mat("plasma magenta",     (1.00, 0.05, 0.55), 3.2)
amber     = create_emission_mat("warning amber",      (1.00, 0.58, 0.07), 2.9)
violet    = create_emission_mat("soft violet",        (0.40, 0.18, 1.00), 2.6)
white_hot = create_emission_mat("white hot core",     (0.85, 1.00, 1.00), 9.0)
dark_metal = create_metal_mat("dark gunmetal",        (0.045, 0.05, 0.062), 1.0, 0.18)
brass      = create_metal_mat("aged brass rails",     (0.72, 0.43, 0.16),   1.0, 0.22)
glass      = create_glass_mat("transparent reactor glass", (0.18, 0.8, 1.0), 0.18)
palette = [cyan, magenta, amber, violet]

# -----------------------------
# Camera path with mid-arc keyframe
# -----------------------------
bpy.ops.object.empty_add(type="PLAIN_AXES", location=(0, 8, 0))
focus = bpy.context.object
focus.name = "Look Target - moving reactor point"
focus.location = (0, -6, 0)
focus.keyframe_insert(data_path="location", frame=1)
focus.location = (0, 20, 0)
focus.keyframe_insert(data_path="location", frame=FRAME_END // 2)
focus.location = (0, 46, 0)
focus.keyframe_insert(data_path="location", frame=FRAME_END)
set_interpolation_bezier(focus)

bpy.ops.object.camera_add(location=(0, -19, 4.2))
camera = bpy.context.object
camera.name = "Camera - reactor flythrough"
scene.camera = camera

# Start
camera.location = (0, -19, 4.2)
look_at(camera, focus.location)
camera.keyframe_insert(data_path="location", frame=1)
camera.keyframe_insert(data_path="rotation_euler", frame=1)
# Mid: swing slightly off-axis for a cinematic arc
camera.location = (-4.5, 16, 5.5)
look_at(camera, (0, 18, 0))
camera.keyframe_insert(data_path="location", frame=FRAME_END // 2)
camera.keyframe_insert(data_path="rotation_euler", frame=FRAME_END // 2)
# End
camera.location = (3.6, 50, 2.2)
look_at(camera, (0, 44, 0))
camera.keyframe_insert(data_path="location", frame=FRAME_END)
camera.keyframe_insert(data_path="rotation_euler", frame=FRAME_END)
set_interpolation_bezier(camera)

camera.data.lens = 28
camera.data.dof.use_dof = True
camera.data.dof.focus_object = focus
camera.data.dof.aperture_fstop = 4.0

# -----------------------------
# Accelerator tunnel
# -----------------------------
bpy.ops.object.empty_add(type="ARROWS", location=(0, 20, 0))
rig = bpy.context.object
rig.name = "Whole tunnel rotation rig"

bpy.ops.mesh.primitive_torus_add(major_radius=4.5, minor_radius=0.045,
                                 major_segments=96, minor_segments=6,
                                 location=(0, -8, 0))
base_ring = bpy.context.object
base_ring.name = "Base instanced torus"
base_ring.data.materials.append(cyan)
base_ring.hide_viewport = True
base_ring.hide_render = True

rings_collection = bpy.data.collections.new("Animated accelerator rings")
scene.collection.children.link(rings_collection)

for i in range(Q["rings"]):
    y = -8 + i * 0.55
    radius = 3.6 + 0.45 * math.sin(i * 0.31) + 0.22 * math.sin(i * 0.07)
    obj = base_ring.copy()
    obj.data = base_ring.data  # linked data: no mesh duplication
    obj.name = f"accelerator_ring_{i:03d}"
    obj.location = (0, y, 0)
    s = radius / 4.5
    obj.scale = (s, s, s)
    obj.rotation_euler = (math.radians(90), math.sin(i * 0.19) * 0.13, i * 0.13)
    # Material assignment: use object-level slot override to avoid touching shared mesh
    obj.data = base_ring.data
    rings_collection.objects.link(obj)
    obj.parent = rig
    # Material override per-instance via material_slots requires unique mesh OR
    # using object color + driver. Simpler: assign a single per-cluster material by
    # cycling palette via small linked-data variants. Done below with 4 base rings.

# Replace per-ring material assignment with 4 colored base meshes so we keep instancing
# but still get color variation.
for obj in list(rings_collection.objects):
    rings_collection.objects.unlink(obj)
    bpy.data.objects.remove(obj, do_unlink=True)

# Create 4 colored base rings (one per palette color), each with its own mesh.
base_rings = []
for ci, mat in enumerate(palette):
    bpy.ops.mesh.primitive_torus_add(major_radius=4.5, minor_radius=0.045,
                                     major_segments=96, minor_segments=6,
                                     location=(0, -100 - ci, 0))
    br = bpy.context.object
    br.name = f"Base ring color {ci}"
    br.data.materials.clear()
    br.data.materials.append(mat)
    br.hide_viewport = True
    br.hide_render = True
    base_rings.append(br)

for i in range(Q["rings"]):
    y = -8 + i * 0.55
    radius = 3.6 + 0.45 * math.sin(i * 0.31) + 0.22 * math.sin(i * 0.07)
    src = base_rings[i % len(base_rings)]
    obj = src.copy()
    obj.data = src.data
    obj.name = f"accelerator_ring_{i:03d}"
    obj.location = (0, y, 0)
    s = radius / 4.5
    obj.scale = (s, s, s)
    obj.rotation_euler = (math.radians(90), math.sin(i * 0.19) * 0.13, i * 0.13)
    obj.hide_viewport = False
    obj.hide_render = False
    rings_collection.objects.link(obj)
    obj.parent = rig
    # Breathing: write absolute scale values to each keyframe, no in-place mutation.
    if i % 2 == 0:
        base_s = s
        obj.scale = (base_s, base_s, base_s)
        obj.keyframe_insert(data_path="scale", frame=1)
        big = base_s * 1.18
        obj.scale = (big, big, big)
        obj.keyframe_insert(data_path="scale", frame=FRAME_END // 2)
        obj.scale = (base_s, base_s, base_s)
        obj.keyframe_insert(data_path="scale", frame=FRAME_END)

add_keyframed_rotation(rig, 1, FRAME_END, z_degrees=120, y_degrees=15)

# Clean up the leftover unused base_ring helper
bpy.data.objects.remove(base_ring, do_unlink=True)

# -----------------------------
# Helical brass rails
# -----------------------------
rails_collection = bpy.data.collections.new("Helical brass rails")
scene.collection.children.link(rails_collection)
for rail_index in range(6):
    curve = bpy.data.curves.new(f"helical_rail_curve_{rail_index}", "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 2
    curve.bevel_depth = 0.025
    curve.bevel_resolution = 3
    poly = curve.splines.new("POLY")
    points = 200
    poly.points.add(points - 1)
    phase = rail_index * (math.tau / 6)
    for j in range(points):
        t = j / (points - 1)
        y = -8 + t * (Q["rings"] * 0.55)
        twist = phase + t * math.tau * 8
        r = 4.35 + 0.12 * math.sin(t * math.tau * 12)
        poly.points[j].co = (math.cos(twist) * r, y, math.sin(twist) * r, 1)
    rail_obj = bpy.data.objects.new(f"spiral rail {rail_index}", curve)
    rail_obj.data.materials.append(brass if rail_index % 2 else dark_metal)
    rails_collection.objects.link(rail_obj)
    rail_obj.parent = rig

# -----------------------------
# Plasma beads — seamless parametric motion, no keyframe collisions
# -----------------------------
bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=6, radius=0.035, location=(0, 0, 0))
bead_mesh_obj = bpy.context.object
bead_mesh_obj.name = "Base plasma bead"
bead_mesh_obj.data.materials.append(white_hot)
bead_mesh_obj.hide_viewport = True
bead_mesh_obj.hide_render = True

bead_collection = bpy.data.collections.new("Instanced orbiting plasma beads")
scene.collection.children.link(bead_collection)

# Use 5 keyframes per bead with offset phase so beads stagger naturally
# while each animation cleanly hits frame_start and frame_end without collision.
for i in range(Q["beads"]):
    bead = bead_mesh_obj.copy()
    bead.data = bead_mesh_obj.data
    bead.name = f"plasma_bead_{i:04d}"
    bead_collection.objects.link(bead)

    phase = random.random() * math.tau
    radius = random.uniform(0.15, 1.35)
    y0 = random.uniform(-9, -3)
    y1 = random.uniform(40, 68)
    spin = random.choice([-1, 1]) * random.uniform(3.5, 8.0)
    # bob_freq controls vertical oscillation cycles across the run
    bob_freq = random.uniform(1.5, 3.0)
    bob_amp = random.uniform(0.4, 1.2)

    for step in range(5):
        t = step / 4.0
        frame = 1 + int(t * (FRAME_END - 1))
        theta = phase + spin * math.tau * t
        y = y0 + (y1 - y0) * t + bob_amp * math.sin(t * math.tau * bob_freq + phase)
        bead.location = (math.cos(theta) * radius, y, math.sin(theta) * radius)
        # Scale on first and last keyframes only — interpolated between
        s = random.uniform(0.65, 1.45)
        bead.scale = (s, s, s)
        bead.keyframe_insert(data_path="location", frame=frame)
        bead.keyframe_insert(data_path="scale", frame=frame)
    set_interpolation_linear(bead)

# -----------------------------
# Crystal shards — instanced from 4 base meshes
# -----------------------------
shards_collection = bpy.data.collections.new("Procedural crystal shards")
scene.collection.children.link(shards_collection)

shard_bases = []
for k in range(4):
    bpy.ops.mesh.primitive_cone_add(
        vertices=random.choice([3, 4, 5]),
        radius1=random.uniform(0.05, 0.10),
        radius2=0.0,
        depth=random.uniform(0.6, 1.2),
        location=(0, -200 - k, 0),
    )
    base = bpy.context.object
    base.name = f"Base shard {k}"
    base.hide_viewport = True
    base.hide_render = True
    shard_bases.append(base)

shard_materials = [glass, cyan, magenta, amber]

for i in range(Q["shards"]):
    y = random.uniform(-6, Q["rings"] * 0.55 - 6)
    angle = random.random() * math.tau
    radius = random.uniform(2.0, 4.0)
    src = random.choice(shard_bases)
    shard = src.copy()
    shard.data = src.data
    shard.name = f"floating_data_shard_{i:03d}"
    shard.location = (math.cos(angle) * radius, y, math.sin(angle) * radius)
    shard.rotation_euler = (random.random() * math.tau,
                            random.random() * math.tau,
                            random.random() * math.tau)
    shard.scale = (random.uniform(0.5, 1.4),) * 3
    shard.hide_viewport = False
    shard.hide_render = False
    # Override material at object level so we keep linked data but get color variety
    shard.material_slots[0].link = "OBJECT"
    shard.material_slots[0].material = random.choice(shard_materials)
    shards_collection.objects.link(shard)
    shard.parent = rig

    shard.keyframe_insert(data_path="rotation_euler", frame=1)
    shard.rotation_euler.x += random.uniform(-math.tau, math.tau)
    shard.rotation_euler.y += random.uniform(-math.tau, math.tau)
    shard.rotation_euler.z += random.uniform(-math.tau, math.tau)
    shard.keyframe_insert(data_path="rotation_euler", frame=FRAME_END)
    set_interpolation_linear(shard)

# -----------------------------
# Central reactor — nested torii, glass containment, pulsing core
# -----------------------------
for idx, (rad, minor, mat, rot) in enumerate([
    (1.05, 0.035, cyan,    (0, 0, 0)),
    (1.32, 0.025, magenta, (math.radians(90), 0, 0)),
    (1.62, 0.018, amber,   (0, math.radians(90), 0)),
]):
    bpy.ops.mesh.primitive_torus_add(major_radius=rad, minor_radius=minor,
                                     major_segments=96, minor_segments=6,
                                     location=(0, 12, 0))
    tor = bpy.context.object
    tor.name = f"gyroscopic reactor orbit {idx}"
    tor.rotation_euler = rot
    tor.data.materials.append(mat)
    add_keyframed_rotation(tor, 1, FRAME_END,
                           z_degrees=360 * (idx + 1),
                           x_degrees=120 * (idx + 1))

# Pulsing white-hot core
bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=0.35, location=(0, 12, 0))
core = bpy.context.object
core.name = "white-hot reactor core"
core.data.materials.append(white_hot)
# Pulse every ~60 frames
pulse_period = 60
for f in range(1, FRAME_END + 1, pulse_period // 2):
    s = 1.0 if (f // (pulse_period // 2)) % 2 == 0 else 1.45
    core.scale = (s, s, s)
    core.keyframe_insert(data_path="scale", frame=f)
set_interpolation_bezier(core)

bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=1.95, location=(0, 12, 0))
containment = bpy.context.object
containment.name = "transparent containment bubble"
containment.data.materials.append(glass)

# -----------------------------
# Rigid body centerpiece
# -----------------------------
if CREATE_RIGID_BODY_CENTERPIECE:
    bpy.ops.rigidbody.world_add()
    if scene.rigidbody_world and scene.rigidbody_world.point_cache:
        scene.rigidbody_world.point_cache.frame_start = 1
        scene.rigidbody_world.point_cache.frame_end = FRAME_END

    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=2.2, depth=0.14, location=(0, 9.7, 0))
    plate = bpy.context.object
    plate.name = "rigid body reactor catch plate"
    plate.data.materials.append(dark_metal)
    bpy.ops.rigidbody.object_add()
    plate.rigid_body.type = "PASSIVE"
    plate.rigid_body.collision_shape = "CYLINDER"

    rb_mats = [cyan, magenta, amber, violet, white_hot]
    marble_count = 64 if QUALITY != "SPICY" else 108
    for i in range(marble_count):
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=12, ring_count=6,
            radius=random.uniform(0.055, 0.13),
            location=(random.uniform(-1.4, 1.4),
                      random.uniform(12.8, 18.5),
                      random.uniform(-1.4, 1.4)),
        )
        marble = bpy.context.object
        marble.name = f"physics_reactor_marble_{i:03d}"
        marble.data.materials.append(random.choice(rb_mats))
        bpy.ops.rigidbody.object_add()
        marble.rigid_body.type = "ACTIVE"
        marble.rigid_body.mass = random.uniform(0.15, 1.0)
        marble.rigid_body.restitution = 0.72
        marble.rigid_body.friction = 0.18
        marble.rigid_body.linear_damping = 0.08
        marble.rigid_body.angular_damping = 0.15

    bpy.ops.object.effector_add(type="VORTEX", location=(0, 12, 0))
    vortex = bpy.context.object
    vortex.name = "reactor vortex force field"
    vortex.field.strength = 16
    vortex.field.flow = 0.65
    vortex.field.noise = 0.15

    if BAKE_RIGID_BODY_TO_KEYFRAMES:
        bpy.ops.object.select_all(action="DESELECT")
        for obj in bpy.context.scene.objects:
            if obj.rigid_body:
                obj.select_set(True)
        bpy.context.view_layer.objects.active = plate
        try:
            bpy.ops.rigidbody.bake_to_keyframes(frame_start=1, frame_end=FRAME_END, step=1)
            print("Rigid body baked to keyframes.")
        except Exception as exc:
            print("Rigid body bake skipped. Bake manually with F3 > Bake To Keyframes.")
            print(exc)

# -----------------------------
# Volumetric fog — kept thin and shaped to camera path
# -----------------------------
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 20, 0))
fog = bpy.context.object
fog.name = "thin volumetric fog box"
fog.scale = (7, 42, 7)
fog_mat = bpy.data.materials.new("thin blue volumetric haze")
fog_mat.use_nodes = True
# NOTE: do NOT set blend_method on a volumetric material — it's surface-only and warns in 4.2+
nodes = fog_mat.node_tree.nodes
nodes.clear()
out = nodes.new("ShaderNodeOutputMaterial")
vol = nodes.new("ShaderNodeVolumeScatter")
safe_set(vol.inputs["Color"],   (0.12, 0.4, 1.0, 1))
safe_set(vol.inputs["Density"], Q["vol_density"])
if "Anisotropy" in vol.inputs:
    safe_set(vol.inputs["Anisotropy"], 0.35)  # forward scatter for nicer light shafts
fog_mat.node_tree.links.new(vol.outputs["Volume"], out.inputs["Volume"])
fog.data.materials.append(fog_mat)

# -----------------------------
# Practical orbiting lights
# -----------------------------
for i in range(5):
    angle = i * math.tau / 5
    bpy.ops.object.light_add(type="POINT",
                             location=(math.cos(angle) * 4.5, 10 + i * 7, math.sin(angle) * 4.5))
    light = bpy.context.object
    light.name = f"orbiting practical light {i}"
    light.data.energy = 280
    base_color = random.choice([(0.1, 0.75, 1.0), (1.0, 0.12, 0.55), (1.0, 0.65, 0.15)])
    light.data.color = jitter_color(base_color, hue_jitter=0.03, val_jitter=0.05)
    light.keyframe_insert(data_path="location", frame=1)
    light.location.y += 12
    light.rotation_euler.z += math.tau
    light.keyframe_insert(data_path="location", frame=FRAME_END)
    set_interpolation_linear(light)

# -----------------------------
# Compositor: Glare gives us bloom (Eevee Next has no built-in bloom anymore)
# -----------------------------
scene.use_nodes = True
tree = scene.node_tree
for node in list(tree.nodes):
    tree.nodes.remove(node)

render_layers = tree.nodes.new("CompositorNodeRLayers")
glare = tree.nodes.new("CompositorNodeGlare")
glare.glare_type = "FOG_GLOW"
glare.quality = "MEDIUM"
glare.threshold = 0.55
glare.size = 7
# A second streak pass gives the lens that anamorphic flare snap
streak = tree.nodes.new("CompositorNodeGlare")
streak.glare_type = "STREAKS"
streak.quality = "MEDIUM"
streak.threshold = 1.5
streak.streaks = 4
streak.angle_offset = 0.0
streak.mix = 0.0  # default add
composite = tree.nodes.new("CompositorNodeComposite")
viewer = tree.nodes.new("CompositorNodeViewer")

tree.links.new(render_layers.outputs["Image"], glare.inputs["Image"])
tree.links.new(glare.outputs["Image"], streak.inputs["Image"])
tree.links.new(streak.outputs["Image"], composite.inputs["Image"])
tree.links.new(streak.outputs["Image"], viewer.inputs["Image"])

# -----------------------------
# Wrap up
# -----------------------------
for obj in bpy.context.scene.objects:
    obj.select_set(False)

try:
    bpy.ops.wm.save_as_mainfile(filepath="//gyroscopic_quantum_bloom_engine_v2.blend")
except Exception as e:
    print(f"Save skipped (no blend path yet): {e}")

print("\nGyroscopic Quantum Bloom Engine v2 built.")
print(f"Engine:     {scene.render.engine}")
print(f"Quality:    {QUALITY}")
print(f"Frames:     1-{FRAME_END} at {FPS}fps")
print(f"Resolution: {RESOLUTION[0]}x{RESOLUTION[1]}")
print("Hero still:  try frame 150 or 220.")
print("Tip: drop QUALITY to PREVIEW to time-test the flythrough before committing.")
print("If volumetrics look swampy, lower vol_density in QUALITY_PRESETS.")
