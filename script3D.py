import bpy
import math

# ---------------------------------------------------------
# SETUP: Clear Scene
# ---------------------------------------------------------
if bpy.ops.object.mode_set.poll():
    bpy.ops.object.mode_set(mode='OBJECT')

bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# ---------------------------------------------------------
# PARAMETERS
# ---------------------------------------------------------
# Main handle block (meters)
# Components stacked: battery box (47×62×11mm) + transformer (62×20×20mm), 62mm along Z
# Depth = 11+20=31mm stack, 36mm min with wires → 42mm with 3mm walls each side
# Width = 47mm battery box → 53mm with 3mm walls each side
# Height = 62mm components + grip/top/bottom margins → 130mm total
handle_width     = 0.047  # X: 45mm — side-to-side width
handle_thickness = 0.09   # Y: 72mm — front-to-back depth (interior Y = 72−2−20 = 50mm)
handle_height    = 0.15    # Z: 150mm — height (62mm components + grip + electrode area)

# Outer edge rounding (kills the sharp corners)
bevel_width = 0.006
bevel_segments = 16

# Finger grooves - cut into the +Y (front) face
groove_count = 4
groove_radius = 0.019        # curve radius of each finger channel
groove_cut_depth = 0.010     # how deep the groove bites into the wall — must be < wall_front
groove_top_margin = 0.022
groove_bottom_margin = 0.018

# ---------------------------------------------------------
# STEP 1: BASE BLOCK
# ---------------------------------------------------------
bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, handle_height / 2))
handle = bpy.context.active_object
handle.name = "Handle_Shell"
handle.scale = (handle_width, handle_thickness, handle_height)
bpy.ops.object.transform_apply(scale=True, location=False, rotation=False)

# ---------------------------------------------------------
# STEP 2: ROUND THE OUTER EDGES FIRST
# ---------------------------------------------------------
# Doing this BEFORE cutting the grooves means the bevel only ever
# touches the plain cube's 12 edges - it can't catch or distort the
# curved groove geometry, which is what likely went wrong last time.
bpy.context.view_layer.objects.active = handle
handle.select_set(True)

bevel_mod = handle.modifiers.new(name="Bevel_Edges", type='BEVEL')
bevel_mod.width = bevel_width
bevel_mod.segments = bevel_segments
bevel_mod.limit_method = 'NONE'   # bevel every edge - right now they're ALL the outer corners we want rounded
bevel_mod.use_clamp_overlap = True
bpy.ops.object.modifier_apply(modifier=bevel_mod.name)

# ---------------------------------------------------------
# STEP 3: FINGER GROOVE CUTTERS
# ---------------------------------------------------------
front_face_y = handle_thickness / 2
groove_center_y = front_face_y - groove_cut_depth + groove_radius

usable_height = handle_height - groove_top_margin - groove_bottom_margin
groove_step = usable_height / (groove_count - 1) if groove_count > 1 else 0

cutters = []
for i in range(groove_count):
    z_pos = groove_bottom_margin + (i * groove_step)

    bpy.ops.mesh.primitive_cylinder_add(
        radius=groove_radius,
        depth=handle_width * 3.0,   # long enough to cut clean through both X sides
        location=(0, groove_center_y, z_pos),
        vertices=32
    )
    cutter = bpy.context.active_object
    cutter.name = f"Cutter_Groove_{i+1}"
    cutter.rotation_euler.y = math.radians(90)
    cutters.append(cutter)

# ---------------------------------------------------------
# STEP 4: BOOLEAN SUBTRACT GROOVES
# ---------------------------------------------------------
bpy.context.view_layer.objects.active = handle

for cutter in cutters:
    bool_mod = handle.modifiers.new(name=f"Bool_{cutter.name}", type='BOOLEAN')
    bool_mod.object = cutter
    bool_mod.operation = 'DIFFERENCE'
    bool_mod.solver = 'EXACT'
    bpy.ops.object.modifier_apply(modifier=bool_mod.name)

bpy.ops.object.select_all(action='DESELECT')
for cutter in cutters:
    cutter.select_set(True)
bpy.ops.object.delete()

# ---------------------------------------------------------
# STEP 5: HOLLOW INTERIOR — 2mm walls, +X face open for access plate
# ---------------------------------------------------------
# The +X face (largest side: handle_thickness × handle_height = 65×150mm) is left
# open so components can be inserted, then closed with a screwed plate.
wall = 0.003  # 2mm wall thickness

wall_front = 0.020  # front wall (groove side): 20mm — must be > groove_cut_depth

cavity_x_min = -handle_width     / 2 + wall        # −X wall: 2mm
cavity_x_max =  handle_width     / 2 + 0.001       # +X: open — cutter extends past surface
cavity_y_min = -handle_thickness / 2 + wall        # back wall (button side): 2mm
cavity_y_max =  handle_thickness / 2 - wall_front  # front wall (groove side): groove_depth + 2mm
cavity_z_min =  wall                                # bottom wall: 2mm
cavity_z_max =  handle_height    - wall             # top wall: 2mm

cx = (cavity_x_min + cavity_x_max) / 2
cy = (cavity_y_min + cavity_y_max) / 2
cz = (cavity_z_min + cavity_z_max) / 2

bpy.ops.mesh.primitive_cube_add(size=1.0, location=(cx, cy, cz))
hollow_cutter = bpy.context.active_object
hollow_cutter.name = "Hollow_Cutter"
hollow_cutter.scale = (
    cavity_x_max - cavity_x_min,
    cavity_y_max - cavity_y_min,
    cavity_z_max - cavity_z_min,
)
bpy.ops.object.transform_apply(scale=True, location=False, rotation=False)

bpy.context.view_layer.objects.active = handle
handle.select_set(True)

bool_hollow = handle.modifiers.new(name="Bool_Hollow", type='BOOLEAN')
bool_hollow.object = hollow_cutter
bool_hollow.operation = 'DIFFERENCE'
bool_hollow.solver = 'EXACT'
bpy.ops.object.modifier_apply(modifier=bool_hollow.name)

bpy.ops.object.select_all(action='DESELECT')
hollow_cutter.select_set(True)
bpy.ops.object.delete()

# ---------------------------------------------------------
# STEP 6: ELECTRODE HORNS — curved tapering "pyramids"
# ---------------------------------------------------------
# Each prong is a curved, tapering tube: WIDE where it emerges from the top
# layer, narrowing as it sweeps up and inward — a "curved pyramid" / horn.
# Front horn grows from the front half (+Y), back horn from the back half (−Y);
# they lean toward each other leaving a ~10mm spark gap between the tips.
# A curved internal bore carries the wire from the cavity up to each tip.
horn_base_radius = 0.0195   # base cross-section radius in Y (18mm → fills half the 72mm top depth)
horn_x_scale     = 1.1    # stretch base in X (round → ellipse) to fill the 45mm width
horn_tip_radius  = 0.006   # 4mm tip (houses the 2mm electrode)
horn_embed       = 0.006   # sink base 4mm into the top so it grows out of the shell
horn_height      = 0.030   # 30mm above the top face
bore_radius      = 0.004   # 1mm radius wire channel (2mm wire)

horn_base_y  = 0.02   # base centres: ±18mm = centre of each top half (bases tangent at centreline)
horn_tip_y   = 0.007   # tips pull in to ±5mm → 10mm spark gap
bore_start_y = 0.015  # wire channel enters cavity at ±14mm (inside front inner face at +16mm)

z_base = handle_height - horn_embed
z_tip  = handle_height + horn_height


def _bezier_tube(name, pts, bevel_depth, bevel_res=6):
    """pts = list of (co, handle_left, handle_right, radius). Returns a capped mesh object."""
    cdata = bpy.data.curves.new(name=name, type='CURVE')
    cdata.dimensions       = '3D'
    cdata.bevel_depth      = bevel_depth
    cdata.bevel_resolution = bevel_res
    cdata.use_fill_caps    = True
    sp = cdata.splines.new('BEZIER')
    sp.bezier_points.add(len(pts) - 1)
    for bp, (co, hl, hr, rad) in zip(sp.bezier_points, pts):
        bp.co = co
        bp.handle_left  = hl
        bp.handle_right = hr
        bp.handle_left_type  = 'FREE'
        bp.handle_right_type = 'FREE'
        bp.radius = rad
    obj = bpy.data.objects.new(name, cdata)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target='MESH')
    return obj


def _apply_bool(target, cutter, op, name):
    bpy.ops.object.select_all(action='DESELECT')
    bpy.context.view_layer.objects.active = target
    target.select_set(True)
    m = target.modifiers.new(name=name, type='BOOLEAN')
    m.object = cutter
    m.operation = op
    m.solver = 'EXACT'
    bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.select_all(action='DESELECT')
    cutter.select_set(True)
    bpy.ops.object.delete()


for sign in (1, -1):
    base_y = sign * horn_base_y
    tip_y  = sign * horn_tip_y
    bsy    = sign * bore_start_y

    # --- outer horn: tapered curved tube, wide base → fine tip ---
    horn = _bezier_tube(
        f"Horn_{'F' if sign > 0 else 'B'}",
        [
            # base: emerges straight up, full width (radius 1.0 × bevel_depth = 18mm)
            ((0.0, base_y, z_base),
             (0.0, base_y, z_base - 0.005),
             (0.0, base_y, z_base + horn_height * 0.6),
             1.0),
            # tip: leans inward, narrow
            ((0.0, tip_y, z_tip),
             (0.0, base_y, z_tip),
             (0.0, tip_y, z_tip + 0.005),
             horn_tip_radius / horn_base_radius),
        ],
        bevel_depth=horn_base_radius,
    )
    # stretch in X so the round base fills the wider 45mm dimension
    horn.select_set(True)
    bpy.context.view_layer.objects.active = horn
    horn.scale.x = horn_x_scale
    bpy.ops.object.transform_apply(scale=True)
    _apply_bool(handle, horn, 'UNION', f"Bool_Horn_{sign}")

    # --- curved wire bore: from inside the cavity up through the tip ---
    bore = _bezier_tube(
        f"Bore_{'F' if sign > 0 else 'B'}",
        [
            # start inside the cavity, below the top wall
            ((0.0, bsy, handle_height - wall - 0.006),
             (0.0, bsy, handle_height - wall - 0.012),
             (0.0, bsy, handle_height + horn_height * 0.5),
             1.0),
            # exit just past the tip (open electrode hole)
            ((0.0, tip_y, z_tip + 0.002),
             (0.0, bsy,   z_tip),
             (0.0, tip_y, z_tip + 0.007),
             1.0),
        ],
        bevel_depth=bore_radius,
    )
    _apply_bool(handle, bore, 'DIFFERENCE', f"Bool_Bore_{sign}")

# ---------------------------------------------------------
# STEP 7: CORNER SCREW BOSSES
# ---------------------------------------------------------
# 4 rectangular blocks at the corners of the interior, flush with the open +X face.
# The cover plate screws into these in the X direction.
boss_size  = 0.008                # 8mm × 8mm cross-section
boss_depth = handle_width - wall - 0.0015 # full interior X: from −X wall inner face to open +X face
boss_hole_radius = 0.002         # pilot hole down each boss for a self-tapping screw
                                  # (×0.6 scale → 0.6mm radius / 1.2mm hole in the print)

boss_x_center = -handle_width / 2 + wall + boss_depth / 2

# Inner face positions (recomputed from handle params + wall thicknesses)
inner_y_front  =  handle_thickness / 2 - wall_front  # front inner face
inner_y_back   = -handle_thickness / 2 + wall         # back inner face
inner_z_bottom =  wall                                 # bottom inner face
inner_z_top    =  handle_height - wall                 # top inner face

boss_corners = [
    (boss_x_center, inner_y_front - boss_size/2, inner_z_bottom + boss_size/2),  # front-bottom
    (boss_x_center, inner_y_front - boss_size/2, inner_z_top    - boss_size/2),  # front-top
    (boss_x_center, inner_y_back  + boss_size/2, inner_z_bottom + boss_size/2),  # back-bottom
    (boss_x_center, inner_y_back  + boss_size/2, inner_z_top    - boss_size/2),  # back-top
]

for i, (bx, by, bz) in enumerate(boss_corners):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, by, bz))
    boss = bpy.context.active_object
    boss.name = f"Boss_{i+1}"
    boss.scale = (boss_depth, boss_size, boss_size)
    bpy.ops.object.transform_apply(scale=True, location=False, rotation=False)

    bpy.context.view_layer.objects.active = handle
    handle.select_set(True)
    bool_boss = handle.modifiers.new(name=f"Bool_Boss_{i+1}", type='BOOLEAN')
    bool_boss.object = boss
    bool_boss.operation = 'UNION'
    bool_boss.solver = 'EXACT'
    bpy.ops.object.modifier_apply(modifier=bool_boss.name)

    bpy.ops.object.select_all(action='DESELECT')
    boss.select_set(True)
    bpy.ops.object.delete()

    # --- pilot hole for the screw: drilled from the +X face, HALF the boss length deep ---
    hole_depth = boss_depth * 0.5
    overshoot  = 0.002                          # poke past the +X face for a clean opening
    hole_x = handle_width / 2 + (overshoot - hole_depth) / 2
    bpy.ops.mesh.primitive_cylinder_add(
        radius=boss_hole_radius,
        depth=hole_depth + overshoot,
        location=(hole_x, by, bz),
        vertices=24,
    )
    hole = bpy.context.active_object
    hole.name = f"BossHole_{i+1}"
    hole.rotation_euler.y = math.radians(90)   # align the bore with X
    bpy.ops.object.transform_apply(rotation=True)

    bpy.context.view_layer.objects.active = handle
    handle.select_set(True)
    hole_bool = handle.modifiers.new(name=f"Bool_BossHole_{i+1}", type='BOOLEAN')
    hole_bool.object = hole
    hole_bool.operation = 'DIFFERENCE'
    hole_bool.solver = 'EXACT'
    bpy.ops.object.modifier_apply(modifier=hole_bool.name)

    bpy.ops.object.select_all(action='DESELECT')
    hole.select_set(True)
    bpy.ops.object.delete()

# ---------------------------------------------------------
# STEP 7.4: BUTTON HOLE — momentary push-button on the back (−Y) face
# ---------------------------------------------------------
# A round hole through the back wall, centred side-to-side (X = 0), opposite the
# finger grooves. Use a MOMENTARY / normally-open push button (on only while held)
# so the spark can't be left on by accident.
# Adjust the two values below (authored size; everything is ×0.6 in the print).
button_radius = 0.01    # hole radius — ×0.6 → 6mm radius / 12mm hole in the print
button_z      = 0.125 # height of the hole CENTRE above the bottom — ×0.6 in the print
                         # (0.075 = mid-height of the 150mm block; raise/lower to taste)

back_face_y = -handle_thickness / 2
bpy.ops.mesh.primitive_cylinder_add(
    radius=button_radius,
    depth=0.02,                              # long enough to cut clean through the back wall
    location=(0.0, back_face_y, button_z),
    vertices=48,
)
btn = bpy.context.active_object
btn.name = "Button_Hole_Cutter"
btn.rotation_euler.x = math.radians(90)      # align the bore with Y (through the back wall)
bpy.ops.object.transform_apply(rotation=True)

bpy.context.view_layer.objects.active = handle
handle.select_set(True)
btn_bool = handle.modifiers.new(name="Bool_Button_Hole", type='BOOLEAN')
btn_bool.object = btn
btn_bool.operation = 'DIFFERENCE'
btn_bool.solver = 'EXACT'
bpy.ops.object.modifier_apply(modifier=btn_bool.name)

bpy.ops.object.select_all(action='DESELECT')
btn.select_set(True)
bpy.ops.object.delete()

# ---------------------------------------------------------
# STEP 7.5: GLOBAL SCALE — shrink the whole finished model uniformly
# ---------------------------------------------------------
# The model is authored at 150mm tall. Rather than editing every number (which
# would desync the horns/bores — their bezier handle offsets are baked in), we
# build it full-size and scale the FINISHED single mesh by one coefficient.
# Everything — walls, grooves, horns, bores, bevels — shrinks by the same ratio.
# Change `target_height` to re-target the whole model in one place.
target_height = 0.090                          # 90mm base block
MODEL_SCALE   = target_height / handle_height   # 90 / 150 = 0.6

bpy.ops.object.select_all(action='DESELECT')
bpy.context.view_layer.objects.active = handle
handle.select_set(True)
handle.scale    = (MODEL_SCALE, MODEL_SCALE, MODEL_SCALE)
handle.location = handle.location * MODEL_SCALE   # keep the base sitting on z=0
bpy.ops.object.transform_apply(scale=True, location=True, rotation=False)

# ---------------------------------------------------------
# STEP 8: SHADING - smooth curves, no SubSurf
# ---------------------------------------------------------
# SubSurf stacked on boolean-cut geometry is the classic cause of a
# lumpy/pinched look right at the cuts - dropped entirely here.
# Edge Split gives smooth shading on curved surfaces while keeping a
# visible break at sharp transitions, and unlike the old auto-smooth
# attribute (removed in Blender 4.1+), it's identical across versions.
bpy.context.view_layer.objects.active = handle
handle.select_set(True)
bpy.ops.object.shade_smooth()

edge_split = handle.modifiers.new(name="Edge_Split", type='EDGE_SPLIT')
edge_split.use_edge_angle = True
edge_split.split_angle = math.radians(40)

# ---------------------------------------------------------
# FINAL: Frame the object in the viewport (skipped safely if no 3D view, e.g. headless run)
# ---------------------------------------------------------
bpy.ops.object.select_all(action='DESELECT')
handle.select_set(True)
bpy.context.view_layer.objects.active = handle

try:
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            for region in area.regions:
                if region.type == 'WINDOW':
                    with bpy.context.temp_override(area=area, region=region):
                        bpy.ops.view3d.view_selected()
                    break
except AttributeError:
    pass  # no active screen/3D viewport (e.g. running headless) - geometry is still complete

print("Handle shell generated: hollow shell, finger grooves, curved electrode horns, open +X face.")
