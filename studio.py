"""Blender entry point. Run through renderforge.py."""
import json
import sys
from math import cos, sin, radians, pi
from pathlib import Path

import bpy
from mathutils import Vector


def finish(color, metal=0, rough=.32):
    mat = bpy.data.materials.new('Studio finish')
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    for socket, value in [('Base Color', mat.diffuse_color), ('Metallic', metal),
                          ('Roughness', rough)]:
        shader.inputs[socket].default_value = value
    return mat


def shape(pos, dims, mat, bevel=.03, axis=None):
    if axis:
        bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=dims[0], depth=dims[1],
                                            location=pos, rotation=(pi/2 if axis == 'y' else 0, 0, 0))
    else:
        bpy.ops.mesh.primitive_cube_add(size=1, location=pos)
        bpy.context.object.dimensions = dims
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj = bpy.context.object
    obj.data.materials.append(mat)
    mod = obj.modifiers.new('Edge highlights', 'BEVEL')
    mod.width, mod.segments = bevel, 6
    obj.modifiers.new('Normals', 'WEIGHTED_NORMAL')
    return obj


def camera_model():
    ink = finish((.014, .019, .024), .32)
    orange = finish((.93, .108, .013), .18)
    orange.name = "Body"
    silver = finish((.56, .55, .5), .78)
    glass = finish((.009, .043, .074), .65, .105)
    shape((0, 0, 1.08), (3.42, 1.08, 2.16), orange, .24)
    shape((-1.26, -.08, 1.08), (.91, 1.26, 2.14), ink, .21)
    for i in range(9):
        shape((-1.51+i*.062, -.71, 1.06), (.026, .024, 1.7), ink, .011)
    for y, radius, depth, mat in [
        (-.56, .895, .13, silver), (-.71, .85, .27, ink),
        (-.86, .81, .06, orange), (-.99, .8, .23, ink),
        (-1.11, .72, .035, silver), (-1.14, .68, .05, ink),
        (-1.17, .54, .025, glass), (-1.19, .39, .02, ink),
        (-1.21, .31, .025, glass)]:
        shape((.33, y, 1.02), (radius, depth), mat, .016, 'y')
    for i in range(72):
        a = i*pi/36
        shape((.33+.8*cos(a), -.99, 1.02+.8*sin(a)), (.016, .18), ink, .006, 'y')
    shape((1.24, -.54, 1.79), (.54, .09, .33), ink, .044)
    shape((1.24, -.59, 1.79), (.4, .03, .21), glass, .014)
    shape((-1.24, 0, 2.19), (.265, .15), silver, .025, 'z')
    shape((-1.24, 0, 2.29), (.186, .08), orange, .02, 'z')
    shape((.96, 0, 2.22), (.32, .18), ink, .024, 'z')
    shape((.12, .54, 1.08), (2.24, .09, 1.59), ink, .042)
    shape((.12, .59, 1.08), (2.08, .03, 1.43), glass, .014)
    for x in (-1.31, 1.44):
        for z in (.64, 1.04, 1.44):
            shape((x, .56, z), (.12, .08), ink, .02, 'y')
    bpy.ops.object.text_add(location=(-.71, -.546, 1.8), rotation=(pi/2, 0, 0))
    label = bpy.context.object.data
    label.body, label.size = 'RF / 01', .17
    label.materials.append(ink)


def aim(obj):
    obj.rotation_euler = (Vector((0, 0, 1.02))-obj.location).to_track_quat('-Z', 'Y').to_euler()


def main(job):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = job['samples']
    scene.cycles.use_denoising = False
    scene.render.resolution_x = scene.render.resolution_y = job['size']
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.world = bpy.data.worlds.new('Ambient')
    scene.world.color = (.38, .38, .38)
    ring = job.get('ring')
    ground, rough = (.63, .61, .56), .75
    if ring:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from ring_studio import build
        ground, rough = build(ring)
        floor = 0
        scene.cycles.max_bounces = 16
        scene.cycles.transmission_bounces = 12
        scene.cycles.sample_clamp_indirect = 4
    elif job.get('model'):
        bpy.ops.import_scene.gltf(filepath=job['model'])
        meshes = [o for o in scene.objects if o.type == 'MESH']
        points = [o.matrix_world @ Vector(p) for o in meshes for p in o.bound_box]
        lo, hi = (Vector([f(v[i] for v in points) for i in range(3)]) for f in (min, max))
        center = (lo+hi)/2
        scale = 3.6 / (hi-lo).length
        for obj in list(scene.objects):
            if obj.type == 'LIGHT':
                obj.hide_render = True
            if not obj.parent:
                obj.location = (obj.location-center)*scale + Vector((0, 0, 1.02))
                obj.scale *= scale
        floor = 1.02-(hi.z-lo.z)*scale/2
    else:
        camera_model()
        floor = 0
    if job.get('override'):
        spec = job['override']
        slots = [slot for obj in scene.objects if obj.type == 'MESH'
                 for slot in obj.material_slots
                 if slot.material and slot.material.name == spec['material']]
        if not slots:
            raise ValueError(f"Material {spec['material']!r} missing on product meshes")
        replacement = finish(*spec['values'])
        for slot in slots:
            slot.material = replacement
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, floor))
    bpy.context.object.data.materials.append(finish(ground, rough=rough))
    for pos, energy, size in [((-4, -4, 6), 530, 4), ((4, -2, 4), 250, 3),
                              ((1, 4, 5), 600, 3)]:
        bpy.ops.object.light_add(type='AREA', location=pos)
        lamp = bpy.context.object
        lamp.data.energy, lamp.data.size = energy, size
        if ring:
            lamp.data.shape = 'RECTANGLE'
            lamp.data.size_y = .85
            lamp.data.energy *= .72
        aim(lamp)
    bpy.ops.object.camera_add()
    cam = scene.camera = bpy.context.object
    cam.data.type = 'ORTHO'
    cam.data.ortho_scale = 3.15 if ring else 4.8
    for shot in job['shots']:
        a = radians(shot['angle'])
        cam.location = (8*sin(a), -8*cos(a), 7.2 if ring else 3.8)
        aim(cam)
        if ring:
            cam.rotation_euler = (Vector((0, 0, 1.27))-cam.location).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = str(Path(job['output']) / shot['file'])
        bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    main(json.loads(sys.argv[-1]))
