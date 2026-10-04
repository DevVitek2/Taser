import bpy
import bmesh
import math

# =========================================================
# COVER PLATE for the open +X face of the TASER1 handle.
# Run in its OWN Blender file — it CLEARS THE SCENE first, then builds only the
# plate. Reuses the main model's parameters + global scale so the 4 screw holes
# land on the handle's corner bosses.
#
# Robust rewrite: all shaping is done with bmesh.ops (no edit-mode operators / no
# selection juggling), bevels use a safe offset, and the holes are drilled LAST on
# clean manifold geometry so a boolean can never wipe the plate.
# =========================================================

# ---------------------------------------------------------
# SETUP: clear scene
# ---------------------------------------------------------
if bpy.ops.object.mode_set.poll():
    bpy.ops.object.mode_set(mode='OBJECT')
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete()

# ---------------------------------------------------------
# PARAMETERS — MUST match script3D.py (authored / full-size values)
# ---------------------------------------------------------
handle_width     = 0.047      # X — matches the case
handle_thickness = 0.09       # Y
handle_height    = 0.15       # Z
bevel_width      = 0.006
wall             = 0.003
wall_front       = 0.020
boss_size        = 0.008
boss_hole_radius = 0.002      # the case's boss PILOT hole (authored) — plate must clear it

target_height = 0.090
SCALE = target_height / handle_height            # 0.6 — keep in sync with script3D.py

# ---------------------------------------------------------
# PLATE PARAMETERS (final, real-world sizes)
# ---------------------------------------------------------
plate_thickness   = 0.003     # 3 mm thick ("0.3" read as 0.3 cm)
corner_segments   = 8         # roundness
arc_offset_frac   = 0.80      # outer quarter-arc size, as a fraction of thickness
                              # (0.80 leaves a tiny clean rim; 1.0 = full quarter round)

# The screw must pass FREELY through the plate but BITE into the boss, so the plate
# hole = the boss hole + clearance. Derived from boss_hole_radius so the two files
# can't silently drift apart.
screw_clearance   = 0.0004    # extra radius (0.4mm) so the screw runs free in the plate
screw_hole_radius = boss_hole_radius * SCALE + screw_clearance   # → 1.6mm radius / 3.2mm hole

# ---------------------------------------------------------
# DERIVED DIMENSIONS
# ---------------------------------------------------------
plate_z       = handle_height * SCALE
corner_radius = bevel_width   * SCALE
face_x        = (handle_width / 2) * SCALE
plate_cx      = face_x + plate_thickness / 2     # plate sits just outside the +X face

inner_y_front = handle_thickness / 2 - wall_front
inner_y_back  = -handle_thickness / 2 + wall
inner_z_bot   = wall
inner_z_top   = handle_height - wall

front_hole_y = inner_y_front - boss_size / 2     # +0.021
back_hole_y  = inner_y_back  + boss_size / 2     # -0.038

# Symmetric trim: keep back edge flush with the case, mirror its margin to the front.
back_edge_y    = -handle_thickness / 2
edge_margin    = back_hole_y - back_edge_y
front_edge_y   = front_hole_y + edge_margin
plate_y_extent = front_edge_y - back_edge_y
plate_y_center = (front_edge_y + back_edge_y) / 2

plate_y  = plate_y_extent * SCALE                # ~43.8 mm
plate_cy = plate_y_center * SCALE                # ~-5.1 mm

screw_holes_yz = [
    (front_hole_y * SCALE, (inner_z_bot + boss_size / 2) * SCALE),
    (front_hole_y * SCALE, (inner_z_top - boss_size / 2) * SCALE),
    (back_hole_y  * SCALE, (inner_z_bot + boss_size / 2) * SCALE),
    (back_hole_y  * SCALE, (inner_z_top - boss_size / 2) * SCALE),
]

# ---------------------------------------------------------
# STEP 1: BUILD THE PLATE WITH bmesh (box + both bevels), then make the object
# ---------------------------------------------------------
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1.0)                 # verts at ±0.5

# scale to plate size and move into place (bake coords into the mesh)
for v in bm.verts:
    v.co.x = v.co.x * plate_thickness + plate_cx
    v.co.y = v.co.y * plate_y         + plate_cy
    v.co.z = v.co.z * plate_z         + plate_z / 2
bm.normal_update()

def _edge_dir(e):
    return e.verts[1].co - e.verts[0].co

# --- round the 4 CORNERS (edges that run along X) ---
try:
    corner_edges = [e for e in bm.edges
                    if abs(_edge_dir(e).x) > abs(_edge_dir(e).y)
                    and abs(_edge_dir(e).x) > abs(_edge_dir(e).z)]
    bmesh.ops.bevel(bm, geom=corner_edges, offset=corner_radius,
                    offset_type='OFFSET', segments=corner_segments,
                    profile=0.5, affect='EDGES', clamp_overlap=True)
    bm.normal_update()
except Exception as ex:
    print("Corner bevel skipped:", ex)

# --- round the OUTER (+X) FACE perimeter into a quarter-arc ---
# (recompute edges from the current bm; pick edges with both verts on the outer face)
try:
    max_x = plate_cx + plate_thickness / 2
    outer_edges = [e for e in bm.edges
                   if e.verts[0].co.x > max_x - 1e-5
                   and e.verts[1].co.x > max_x - 1e-5]
    bmesh.ops.bevel(bm, geom=outer_edges, offset=plate_thickness * arc_offset_frac,
                    offset_type='OFFSET', segments=max(corner_segments, 8),
                    profile=0.5, affect='EDGES', clamp_overlap=True)
    bm.normal_update()
except Exception as ex:
    print("Outer-edge bevel skipped:", ex)

mesh = bpy.data.meshes.new("Cover_Plate")
bm.to_mesh(mesh)
bm.free()
plate = bpy.data.objects.new("Cover_Plate", mesh)
bpy.context.collection.objects.link(plate)

# ---------------------------------------------------------
# STEP 2: SCREW HOLES — drilled LAST on the finished, manifold plate
# ---------------------------------------------------------
for i, (hy, hz) in enumerate(screw_holes_yz):
    bpy.ops.mesh.primitive_cylinder_add(
        radius=screw_hole_radius,
        depth=plate_thickness * 4.0,
        location=(plate_cx, hy, hz),
        vertices=24,
    )
    drill = bpy.context.active_object
    drill.rotation_euler.y = math.radians(90)        # align bore with X
    bpy.ops.object.transform_apply(rotation=True)

    bpy.context.view_layer.objects.active = plate
    plate.select_set(True)
    m = plate.modifiers.new(name=f"Bool_Hole_{i+1}", type='BOOLEAN')
    m.object = drill
    m.operation = 'DIFFERENCE'
    m.solver = 'EXACT'
    bpy.ops.object.modifier_apply(modifier=m.name)

    bpy.ops.object.select_all(action='DESELECT')
    drill.select_set(True)
    bpy.ops.object.delete()

# ---------------------------------------------------------
# STEP 3: SHADING
# ---------------------------------------------------------
bpy.context.view_layer.objects.active = plate
plate.select_set(True)
bpy.ops.object.shade_smooth()
es = plate.modifiers.new(name="Edge_Split", type='EDGE_SPLIT')
es.use_edge_angle = True
es.split_angle = math.radians(40)

# ---------------------------------------------------------
# FINAL: frame in viewport (safe if headless)
# ---------------------------------------------------------
bpy.ops.object.select_all(action='DESELECT')
plate.select_set(True)
bpy.context.view_layer.objects.active = plate
try:
    for area in bpy.context.screen.areas:
        if area.type == 'VIEW_3D':
            for region in area.regions:
                if region.type == 'WINDOW':
                    with bpy.context.temp_override(area=area, region=region):
                        bpy.ops.view3d.view_selected()
                    break
except AttributeError:
    pass

print(f"Cover plate generated: {plate_y*1000:.1f} x {plate_z*1000:.1f} mm, "
      f"{plate_thickness*1000:.1f} mm thick, 4 x {screw_hole_radius*2000:.1f} mm holes. "
      f"Look for 'Cover_Plate' in the Outliner.")
