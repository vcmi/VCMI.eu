"""Converts Blender file of the VCMI shield into files used by the home page:

    blender -b --factory-startup tools/vcmi-shield-v3.blend -P tools/build_shield.py -- <output directory>

Creates simplified model with baked textures (shield.glb) and an image for browsers without WebGL (shield.webp)
Requires Blender 5.0 or newer
"""
import json
import os
import struct
import sys

import bpy
import numpy as np

TRIANGLES = {"Shield": 12000, "Rivets": 4800, "LogoGold": 5000, "LogoOutline": 7000}
TEXTURE_SIZE = 2048
BACK_SIDE_SCALE = 0.55 # back side is rarely visible, so it gets less space in textures
OUTPUT = sys.argv[sys.argv.index("--") + 1]

scene = bpy.context.scene

def select(objects, active):
    bpy.ops.object.select_all(action='DESELECT')
    for x in objects:
        x.select_set(True)
    bpy.context.view_layer.objects.active = active

def render_fallback():
    scene.render.engine = 'CYCLES'
    scene.cycles.samples = 128
    scene.cycles.use_denoising = True
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = 1000
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'WEBP'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.image_settings.quality = 88
    scene.render.filepath = os.path.join(OUTPUT, "shield.webp")
    scene.camera = bpy.data.objects['IconCamera']
    bpy.ops.render.render(write_still=True)

def improve_back_side():
    """Replaces plain color of the back side with steel of the front side, with subtle brushing and hammer marks"""
    material = bpy.data.materials["Shield_Steel"].copy()
    tree = material.node_tree
    shader = next(x for x in tree.nodes if x.type == 'BSDF_PRINCIPLED')
    coordinates = tree.nodes.new('ShaderNodeTexCoord')

    def add_math(operation, first, second):
        node = tree.nodes.new('ShaderNodeMath')
        node.operation = operation
        for x, value in zip(node.inputs, [first, second]):
            if isinstance(value, (int, float)):
                x.default_value = value
            else:
                tree.links.new(value, x)
        return node.outputs[0]

    mapping = tree.nodes.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value = (4, 150, 4)
    tree.links.new(coordinates.outputs['Object'], mapping.inputs['Vector'])
    brushing = tree.nodes.new('ShaderNodeTexNoise')
    brushing.inputs['Scale'].default_value = 1
    brushing.inputs['Detail'].default_value = 5
    tree.links.new(mapping.outputs['Vector'], brushing.inputs['Vector'])

    marks = tree.nodes.new('ShaderNodeTexNoise')
    marks.inputs['Scale'].default_value = 14
    marks.inputs['Detail'].default_value = 2
    tree.links.new(coordinates.outputs['Object'], marks.inputs['Vector'])

    structure = add_math('ADD', add_math('MULTIPLY', brushing.outputs[0], 0.7), add_math('MULTIPLY', marks.outputs[0], 0.3))
    color = tree.nodes.new('ShaderNodeVectorMath')
    color.operation = 'SCALE'
    tree.links.new(shader.inputs['Base Color'].links[0].from_socket, color.inputs['Vector'])
    tree.links.new(add_math('ADD', add_math('MULTIPLY', structure, 0.3), 0.3), color.inputs['Scale'])
    tree.links.new(color.outputs['Vector'], shader.inputs['Base Color'])
    tree.links.new(add_math('ADD', add_math('MULTIPLY', structure, 0.4), 0.2), shader.inputs['Roughness'])

    for slot in bpy.data.objects["Shield"].material_slots:
        if slot.material.name == "Shield_Back":
            slot.material = material

def create_source(name):
    """Returns copy with applied modifiers and transform"""
    evaluated = bpy.data.objects[name].evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = bpy.data.meshes.new_from_object(evaluated)
    source = bpy.data.objects.new(name + "Source", mesh)
    source.matrix_world = evaluated.matrix_world.copy()
    scene.collection.objects.link(source)
    return source

def create_simplified(source, triangles):
    target = source.copy()
    target.data = source.data.copy()
    scene.collection.objects.link(target)
    target.data.calc_loop_triangles()
    modifier = target.modifiers.new("Decimate", 'DECIMATE')
    modifier.ratio = triangles / len(target.data.loop_triangles)
    modifier.use_collapse_triangulate = True
    select([target], target)
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    bpy.ops.object.shade_auto_smooth(angle=0.6)
    for x in list(target.modifiers):
        bpy.ops.object.modifier_apply(modifier=x.name)
    return target

def find_back_side(target):
    """Returns polygons that face away from the camera, which looks along +Y"""
    rotation = target.matrix_world.to_3x3()
    return [x for x in target.data.polygons if (rotation @ x.normal).normalized().y > 0.5]

def unwrap(targets):
    select(targets, targets[0])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=1.15, island_margin=0.001)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.object.mode_set(mode='OBJECT')
    for target in targets:
        uvs = target.data.uv_layers.active.data
        for polygon in find_back_side(target):
            for i in polygon.loop_indices:
                uvs[i].uv *= BACK_SIDE_SCALE
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(margin=0.002, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')

def route_to_emission(material, input_name):
    """Makes the material emit an input of its principled shader. Returns function that reverts it"""
    tree = material.node_tree
    shader = next(x for x in tree.nodes if x.type == 'BSDF_PRINCIPLED')
    output = next(x for x in tree.nodes if x.type == 'OUTPUT_MATERIAL')
    emission = tree.nodes.new('ShaderNodeEmission')
    value = shader.inputs[input_name]
    if value.is_linked:
        tree.links.new(value.links[0].from_socket, emission.inputs['Color'])
    else:
        x = value.default_value
        emission.inputs['Color'].default_value = tuple(x) if hasattr(x, '__len__') else (x, x, x, 1)
    tree.links.new(emission.outputs[0], output.inputs['Surface'])

    def revert():
        tree.links.new(shader.outputs[0], output.inputs['Surface'])
        tree.nodes.remove(emission)
    return revert

def bake(pairs, name, bake_type, input_name=None, color_space='Non-Color'):
    """Transfers surface of detailed objects to textures of simplified objects"""
    image = bpy.data.images.new(name, TEXTURE_SIZE, TEXTURE_SIZE, float_buffer=False)
    image.colorspace_settings.name = color_space
    material = bpy.data.materials.new("Bake")
    material.use_nodes = True
    node = material.node_tree.nodes.new('ShaderNodeTexImage')
    node.image = image
    material.node_tree.nodes.active = node

    used = {slot.material for source, _ in pairs for slot in source.material_slots if slot.material}
    reverts = [route_to_emission(x, input_name) for x in used] if input_name else []
    for i, (source, target) in enumerate(pairs):
        target.data.materials.clear()
        target.data.materials.append(material)
        select([source, target], target)
        bpy.ops.object.bake(type=bake_type, use_selected_to_active=True, cage_extrusion=0.004, max_ray_distance=0.02, margin=6, use_clear=i == 0)
    for revert in reverts:
        revert()
    return image

def get_pixels(image):
    pixels = np.empty(TEXTURE_SIZE * TEXTURE_SIZE * 4, dtype=np.float32)
    image.pixels.foreach_get(pixels)
    return pixels.reshape(-1, 4)

def combine(occlusion, roughness, metallic):
    """Stores values in red, green and blue channel, as required by glTF"""
    image = bpy.data.images.new("orm", TEXTURE_SIZE, TEXTURE_SIZE)
    image.colorspace_settings.name = 'Non-Color'
    pixels = np.ones((TEXTURE_SIZE * TEXTURE_SIZE, 4), dtype=np.float32)
    for channel, x in enumerate([occlusion, roughness, metallic]):
        pixels[:, channel] = get_pixels(x)[:, 0]
    image.pixels.foreach_set(pixels.ravel())
    image.scale(TEXTURE_SIZE // 2, TEXTURE_SIZE // 2)
    return image

def create_material(color, orm):
    material = bpy.data.materials.new("ShieldBaked")
    material.use_nodes = True
    tree = material.node_tree
    shader = next(x for x in tree.nodes if x.type == 'BSDF_PRINCIPLED')

    def add_texture(image):
        image.pack()
        node = tree.nodes.new('ShaderNodeTexImage')
        node.image = image
        return node.outputs['Color']

    tree.links.new(add_texture(color), shader.inputs['Base Color'])
    separate = tree.nodes.new('ShaderNodeSeparateColor')
    tree.links.new(add_texture(orm), separate.inputs[0])
    tree.links.new(separate.outputs['Green'], shader.inputs['Roughness'])
    tree.links.new(separate.outputs['Blue'], shader.inputs['Metallic'])
    return material

def quantize(path):
    """Stores vertices as integers (KHR_mesh_quantization), which reduces their size by half"""
    with open(path, "rb") as file:
        data = file.read()
    json_size = struct.unpack_from('<I', data, 12)[0]
    gltf = json.loads(data[20:20 + json_size])
    binary = data[28 + json_size:]
    chunks = [binary[x.get("byteOffset", 0):][:x["byteLength"]] for x in gltf["bufferViews"]]

    # all coordinates are between -1 and 1. Vertices are padded to a multiple of 4 bytes
    formats = {"POSITION": (3, np.int16, 5122, 32767, 8), "NORMAL": (3, np.int8, 5120, 127, 4), "TEXCOORD_0": (2, np.uint16, 5123, 65535, 4)}
    for name, accessor_id in gltf["meshes"][0]["primitives"][0]["attributes"].items():
        size, dtype, component_type, scale, stride = formats[name]
        accessor = gltf["accessors"][accessor_id]
        view_id = accessor["bufferView"]
        values = np.frombuffer(chunks[view_id], dtype=np.float32).reshape(-1, size)
        values = np.round(np.clip(values, np.iinfo(dtype).min / scale, 1) * scale).astype(dtype)
        padded = np.zeros((len(values), stride // values.itemsize), dtype=dtype)
        padded[:, :size] = values
        chunks[view_id] = padded.tobytes()
        gltf["bufferViews"][view_id]["byteStride"] = stride
        accessor.update(componentType=component_type, normalized=True)
        if name == "POSITION":
            accessor.update(min=values.min(axis=0).tolist(), max=values.max(axis=0).tolist())

    offset = 0
    for i, (view, chunk) in enumerate(zip(gltf["bufferViews"], chunks)):
        chunks[i] = chunk + bytes(-len(chunk) % 4)
        view.update(byteOffset=offset, byteLength=len(chunk))
        offset += len(chunks[i])
    gltf["buffers"][0]["byteLength"] = offset
    for key in ["extensionsUsed", "extensionsRequired"]:
        gltf[key] = gltf.get(key, []) + ["KHR_mesh_quantization"]

    text = json.dumps(gltf, separators=(',', ':')).encode()
    text += b' ' * (-len(text) % 4)
    with open(path, "wb") as file:
        file.write(struct.pack('<4sII', b'glTF', 2, 28 + len(text) + offset))
        file.write(struct.pack('<I4s', len(text), b'JSON') + text)
        file.write(struct.pack('<I4s', offset, b'BIN\0') + b''.join(chunks))

render_fallback()
improve_back_side()

pairs = []
for name, triangles in TRIANGLES.items():
    source = create_source(name)
    pairs.append((source, create_simplified(source, triangles)))
for x in list(scene.objects):
    if all(x not in pair for pair in pairs):
        bpy.data.objects.remove(x)
targets = [target for _, target in pairs]
for polygon in find_back_side(targets[list(TRIANGLES).index("Shield")]):
    polygon.use_smooth = False # consists of two flat areas
unwrap(targets)

scene.cycles.samples = 1
color = bake(pairs, "color", 'EMIT', "Base Color", 'sRGB')
roughness = bake(pairs, "roughness", 'EMIT', "Roughness")
metallic = bake(pairs, "metallic", 'EMIT', "Metallic")
scene.cycles.samples = 64
scene.world.light_settings.distance = 0.15
occlusion = bake(pairs, "occlusion", 'AO')

material = create_material(color, combine(occlusion, roughness, metallic))
for target in targets:
    target.data.materials.clear()
    target.data.materials.append(material)
for source, _ in pairs:
    bpy.data.objects.remove(source)
select(targets, targets[0])
bpy.ops.object.join()
bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
bpy.ops.object.origin_set(type='ORIGIN_GEOMETRY', center='BOUNDS')
targets[0].location = (0, 0, 0)

model_path = os.path.join(OUTPUT, "shield.glb")
bpy.ops.export_scene.gltf(filepath=model_path, export_format='GLB', use_selection=True,
    export_image_format='WEBP', export_image_quality=85, export_animations=False, export_yup=True)
quantize(model_path)
