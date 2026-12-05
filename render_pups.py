# Renders each puppy face onto a lit 3D plush ball in Blender.
# Run: Blender -b -P render_pups.py -- <tex_dir> <out_dir> [size] [only_index]
import bpy, bmesh, math, sys, os
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
TEX, OUT = argv[0], argv[1]
SIZE = int(argv[2]) if len(argv) > 2 else 512
ONLY = int(argv[3]) if len(argv) > 3 and argv[3] != '-' else None
SYM = len(argv) > 4 and argv[4] == 'sym'  # front-on light only, so the ball can spin in-plane
os.makedirs(OUT, exist_ok=True)

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene

# ---------- render settings ----------
scn.render.engine = 'CYCLES'
cy = scn.cycles
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    prefs.compute_device_type = 'METAL'
    prefs.get_devices()
    for d in prefs.devices:
        d.use = True
    cy.device = 'GPU'
except Exception as e:
    print('GPU setup failed, using CPU', e)
cy.samples = 96
cy.use_denoising = True
cy.max_bounces = 6
scn.render.film_transparent = True
scn.render.resolution_x = scn.render.resolution_y = SIZE
scn.render.resolution_percentage = 100
scn.render.image_settings.file_format = 'PNG'
scn.render.image_settings.color_mode = 'RGBA'
scn.render.image_settings.compression = 90
scn.view_settings.view_transform = 'Standard'
scn.view_settings.look = 'None'
scn.view_settings.exposure = 0.0
scn.render.filter_size = 1.2

# ---------- the ball ----------
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=192, v_segments=96, radius=1.0)
me = bpy.data.meshes.new('ball')
bm.to_mesh(me)
bm.free()
for p in me.polygons:
    p.use_smooth = True
ball = bpy.data.objects.new('ball', me)
scn.collection.objects.link(ball)

# Face projection, same as the game's: front-facing with a gentle equal-angle wrap,
# so the drawing reads straight on and curls around the sides.
uv = me.uv_layers.new(name='face')
HP, B = math.pi / 2, 0.5
for loop in me.loops:
    n = me.vertices[loop.vertex_index].co.normalized()
    cx, cy_, nz = n.x, -n.z, -n.y            # screen x right, screen y down, toward camera
    u = cx + (math.atan2(cx, max(nz, 0.0)) / HP - cx) * B
    v = cy_ + (math.asin(max(-1, min(1, cy_))) / HP - cy_) * B
    uv.data[loop.index].uv = ((u + 1) / 2, 1 - (v + 1) / 2)

# ---------- plush material ----------
mat = bpy.data.materials.new('plush')
mat.use_nodes = True
nt = mat.node_tree
N, Lk = nt.nodes, nt.links
N.clear()
out = N.new('ShaderNodeOutputMaterial')
bsdf = N.new('ShaderNodeBsdfPrincipled')
col = N.new('ShaderNodeTexImage'); col.interpolation = 'Cubic'; col.extension = 'EXTEND'
hgt = N.new('ShaderNodeTexImage'); hgt.interpolation = 'Cubic'; hgt.extension = 'EXTEND'
uvn = N.new('ShaderNodeUVMap'); uvn.uv_map = 'face'
for t in (col, hgt):
    Lk.new(uvn.outputs['UV'], t.inputs['Vector'])
Lk.new(col.outputs['Color'], bsdf.inputs['Base Color'])

# matte all over: felt plush, no gloss anywhere
bw = N.new('ShaderNodeRGBToBW')
ramp = N.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].position = 0.12; ramp.color_ramp.elements[0].color = (0.9, 0.9, 0.9, 1)
ramp.color_ramp.elements[1].position = 0.30; ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1)
Lk.new(col.outputs['Color'], bw.inputs['Color'])
Lk.new(bw.outputs['Val'], ramp.inputs['Fac'])
Lk.new(ramp.outputs['Color'], bsdf.inputs['Roughness'])
# fur only where it's bright: sheen fades out on eyes/nose
sh = N.new('ShaderNodeMath'); sh.operation = 'MULTIPLY'; sh.inputs[1].default_value = 0.15
Lk.new(ramp.outputs['Color'], sh.inputs[0])
Lk.new(sh.outputs['Value'], bsdf.inputs['Sheen Weight'])
bsdf.inputs['Sheen Roughness'].default_value = 0.45
bsdf.inputs['Sheen Tint'].default_value = (1.0, 0.97, 0.93, 1)
bsdf.inputs['Subsurface Weight'].default_value = 0.08
bsdf.inputs['Subsurface Radius'].default_value = (1.0, 0.45, 0.3)
bsdf.inputs['Subsurface Scale'].default_value = 0.05
bsdf.inputs['Specular IOR Level'].default_value = 0.12

# sculpted relief: ears, muzzle, nose and eyes rise slightly off the ball
bump = N.new('ShaderNodeBump')
bump.inputs['Strength'].default_value = 0.4
bump.inputs['Distance'].default_value = 0.06
Lk.new(hgt.outputs['Color'], bump.inputs['Height'])
# fine fuzz so it reads as felt, not plastic
noise = N.new('ShaderNodeTexNoise')
noise.inputs['Scale'].default_value = 260.0
noise.inputs['Detail'].default_value = 6.0
bump2 = N.new('ShaderNodeBump')
bump2.inputs['Strength'].default_value = 0.08
bump2.inputs['Distance'].default_value = 0.004
Lk.new(noise.outputs['Fac'], bump2.inputs['Height'])
Lk.new(bump.outputs['Normal'], bump2.inputs['Normal'])
Lk.new(bump2.outputs['Normal'], bsdf.inputs['Normal'])
Lk.new(bsdf.outputs['BSDF'], out.inputs['Surface'])
ball.data.materials.append(mat)

# ---------- camera: straight on, ball fills the frame ----------
cam_d = bpy.data.cameras.new('cam')
cam_d.type = 'ORTHO'
cam_d.ortho_scale = 2.0
cam = bpy.data.objects.new('cam', cam_d)
cam.location = (0, -10, 0)
cam.rotation_euler = (math.radians(90), 0, 0)
scn.collection.objects.link(cam)
scn.camera = cam

# ---------- lights: soft key upper-left, warm fill, cool rim ----------
def area(name, loc, energy, size, color):
    d = bpy.data.lights.new(name, 'AREA')
    d.energy, d.size, d.color = energy, size, color
    o = bpy.data.objects.new(name, d)
    o.location = loc
    o.rotation_euler = (Vector((0, 0, 0)) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    scn.collection.objects.link(o)
if SYM:
    area('front', (0, -7.0, 0), 720, 9.0, (1.0, 0.98, 0.95))
else:
    area('key', (-3.2, -4.2, 3.6), 380, 4.5, (1.0, 0.97, 0.92))
    area('fill', (4.5, -3.0, -0.6), 150, 6.0, (1.0, 0.9, 0.85))
    area('rim', (1.5, 3.5, 3.0), 200, 3.0, (0.9, 0.95, 1.0))
    area('bounce', (0, -2.0, -4.5), 70, 5.0, (1.0, 0.85, 0.8))

world = bpy.data.worlds.new('w')
world.use_nodes = True
world.node_tree.nodes['Background'].inputs['Color'].default_value = (1.0, 0.95, 0.9, 1)
world.node_tree.nodes['Background'].inputs['Strength'].default_value = 0.4
scn.world = world

# ---------- render every pup, eyes open and blinking ----------
for i in range(11):
    if ONLY is not None and i != ONLY:
        continue
    hgt.image = bpy.data.images.load(os.path.join(TEX, f'pup{i}_height.png'))
    hgt.image.colorspace_settings.name = 'Non-Color'
    for tag in ('open', 'closed'):
        col.image = bpy.data.images.load(os.path.join(TEX, f'pup{i}_{tag}.png'))
        scn.render.filepath = os.path.join(OUT, f'pup{i}_{tag}.png')
        bpy.ops.render.render(write_still=True)
        print('wrote', scn.render.filepath)
