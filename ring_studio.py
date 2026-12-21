"""Procedural visual concepts. Blender runs this module in a fresh scene."""
from math import cos, sin, pi

import bpy

from jewellery import METALS, STONES, SETS


def surface(name, rgb, metal=1, rough=.14, ior=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get('Principled BSDF')
    shader.inputs['Base Color'].default_value = (*rgb, 1)
    shader.inputs['Metallic'].default_value = metal
    shader.inputs['Roughness'].default_value = rough
    if ior:
        shader.inputs['Transmission Weight'].default_value = .92
        shader.inputs['IOR'].default_value = ior
        shader.inputs['Coat Weight'].default_value = .16
    return mat


def torus(pos, major, minor, mat, upright=False):
    bpy.ops.mesh.primitive_torus_add(location=pos, major_radius=major, minor_radius=minor,
                                    rotation=(pi/2 if upright else 0, 0, 0),
                                    major_segments=128 if upright else 64, minor_segments=24)
    obj = bpy.context.object
    obj.data.materials.append(mat)
    if upright:
        obj.scale.z = 1.3
    bpy.ops.object.shade_smooth()


def stone(center, radius, mat, metal):
    """Closed crown, girdle and pavilion with alternating facet offsets."""
    verts, faces = [], []
    for r, h, twist in [(1, -.05, 0), (1, 0, 0), (.79, .24, .5), (.52, .36, 0)]:
        for i in range(16):
            a = (i+twist)*pi/8
            verts.append((radius*r*cos(a), radius*r*sin(a), radius*h))
    verts.append((0, 0, -.73*radius))
    for i in range(16):
        j = (i+1) % 16
        faces.append((j, i, 64))
        faces.append((i, j, j+16, i+16))
        a, b = i+16, j+16
        faces.extend([(a, b, a+16), (b, b+16, a+16)])
        a, b = i+32, j+32
        faces.extend([(a, b, b+16), (a, b+16, a+16)])
    faces.append(tuple(range(48, 64)))
    mesh = bpy.data.meshes.new('Round cut')
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(mat)
    obj = bpy.data.objects.new('Faceted stone', mesh)
    bpy.context.collection.objects.link(obj)
    obj.location = center
    x, y, z = center
    torus((x, y, z-radius*.08), radius, radius*.085, metal)
    for i in range(4):
        a = pi/4+i*pi/2
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=.09*radius,
            location=(x+radius*.97*cos(a), y+radius*.97*sin(a), z))
        prong = bpy.context.object
        prong.scale.z = 2.1
        prong.data.materials.append(metal)
        bpy.ops.object.shade_smooth()


def build(spec):
    metal = surface('Band', METALS[spec['metal']])
    tint, ior = STONES[spec['stone']]
    center = surface('Center', tint, 0, .022, ior)
    accent = surface('Accents', STONES['ice'][0], 0, .025, 2.4)
    torus((0, 0, 1.1), 1, .1, metal, True)
    design = spec['design']
    r = .35 if design == 'halo' else .435
    bpy.ops.mesh.primitive_cone_add(vertices=96, radius1=.23, radius2=r,
                                   depth=.19, location=(0, 0, 2.205))
    cup = bpy.context.object
    cup.data.materials.append(metal)
    edge = cup.modifiers.new('Polished edge', 'BEVEL')
    edge.width, edge.segments = .022, 4
    stone((0, 0, 2.34), r, center, metal)
    if design == 'halo':
        torus((0, 0, 2.215), .43, .085, metal)
        for i in range(14):
            a = i*pi/7
            stone((.467*cos(a), .467*sin(a), 2.297), .09, accent, metal)
    if design == 'trilogy':
        for direction in (-1, 1):
            x = direction*.615
            bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=.1, radius2=.21,
                                           depth=.21, location=(x, 0, 2.01))
            bpy.context.object.data.materials.append(metal)
            stone((x, 0, 2.135), .21, accent, metal)
    return SETS[spec['studio']]
