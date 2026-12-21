"""Generate ten simple faceted jar GLBs in a new folder using Blender."""
import json
from pathlib import Path
import sys

import bpy


def build(base):
    base.mkdir(parents=True, exist_ok=False)
    rows = []
    for i in range(10):
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.mesh.primitive_cylinder_add(vertices=6+i, radius=1, depth=1.2+i*.16)
        obj = bpy.context.object
        mat = bpy.data.materials.new('Shell')
        mat.use_nodes = True
        obj.data.materials.append(mat)
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=.65, depth=.3,
                                            location=(0, 0, .75+i*.08))
        name = f'jar-{i}.glb'
        bpy.ops.export_scene.gltf(filepath=str(base / name))
        rows.append(dict(sku=f'jar-{i}', model=name, material='Shell',
                         finish=['cobalt', 'brass'][i % 2]))
    (base / 'jobs.json').write_text(json.dumps(rows, indent=2) + '\n', encoding='utf8')
    settings = dict(views=12, start=330, size=128, samples=1)
    (base / 'small.json').write_text(json.dumps(settings) + '\n', encoding='utf8')


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--')+1:]
    if len(args) != 1:
        raise ValueError('Expected one new directory after --')
    build(Path(args[0]).resolve())
