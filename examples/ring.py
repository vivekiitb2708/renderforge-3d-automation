"""Build a stylized blue solitaire for a RenderForge proof shoot."""
from math import cos, sin, pi
from pathlib import Path
import sys

import bpy


def material(name, color, metal, rough):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*color, 1)
    shader.inputs['Metallic'].default_value = metal
    shader.inputs['Roughness'].default_value = rough
    return mat


def build(path):
    if path.exists() or path.suffix.lower() != '.glb':
        raise ValueError('Choose a new .glb file')
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    gold = material('Band', (.98, .58, .18), .94, .17)
    blue = material('Stone', (.008, .065, .42), .44, .105)
    bpy.ops.mesh.primitive_torus_add(major_radius=1, minor_radius=.115,
                                    major_segments=144, minor_segments=36,
                                    rotation=(pi/2, 0, 0))
    band = bpy.context.object
    band.scale.z = 1.35
    band.data.materials.append(gold)
    bpy.ops.object.shade_smooth()
    bpy.ops.mesh.primitive_cone_add(vertices=96, radius1=.22, radius2=.45,
                                   depth=.26, location=(0, 0, 1.09))
    cup = bpy.context.object
    cup.data.materials.append(gold)
    edge = cup.modifiers.new('Rim', 'BEVEL')
    edge.width, edge.segments = .025, 4
    bpy.ops.mesh.primitive_torus_add(major_radius=.435, minor_radius=.038,
                                    major_segments=96, location=(0, 0, 1.23))
    bpy.context.object.data.materials.append(gold)
    bpy.ops.object.shade_smooth()
    vertices, faces = [], []
    for radius, z, offset in [(.42, 1.235, 0), (.34, 1.35, .5), (.22, 1.41, 0)]:
        for i in range(16):
            a = (i+offset)*pi/8
            vertices.append((radius*cos(a), radius*sin(a), z))
    for level in (0, 16):
        for i in range(16):
            a, b = level+i, level+(i+1)%16
            faces.extend([(a, b, a+16), (b, b+16, a+16)])
    faces.extend([tuple(range(15, -1, -1)), tuple(range(32, 48))])
    mesh = bpy.data.meshes.new('Faceted crown')
    mesh.from_pydata(vertices, [], faces)
    mesh.materials.append(blue)
    bpy.context.collection.objects.link(bpy.data.objects.new('Solitaire', mesh))
    bpy.ops.export_scene.gltf(filepath=str(path), export_apply=True)


if __name__ == '__main__':
    build(Path(sys.argv[sys.argv.index('--')+1]).resolve())
