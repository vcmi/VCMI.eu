"""Renders the image of the VCMI shield that is shown on the home page, from its Blender file:

    blender -b --factory-startup tools/vcmi-shield-v3.blend -P tools/build_shield.py -- <output directory>

Creates shield.webp. Requires Blender 5.0 or newer
"""
import os
import sys

import bpy

OUTPUT = sys.argv[sys.argv.index("--") + 1]

scene = bpy.context.scene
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
