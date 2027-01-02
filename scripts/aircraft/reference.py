"""Makes the three reference pictures for the aircraft models with SDXL on a running ComfyUI (127.0.0.1:8188).

python reference.py <folder>     writes c47.png, mig23.png, cessna.png there
Then: python image_to_3d.py <folder>/c47.png c47 --faces=30000 --trellis   (mig23: 10000, cessna: 12000)
"""
import json
import os
import pathlib
import shutil
import sys
import time
import urllib.request

HOST = 'http://127.0.0.1:8188'
OUTPUT = pathlib.Path(os.environ.get('COMFY_OUTPUT', r'D:\Comfy-Desktop\ComfyUI-Shared\output'))
NEGATIVE = ('text, letters, watermark, people, ground, runway, sky, clouds, shadow, four engines, cropped, out of '
            'frame, multiple aircraft, cartoon, drawing, blurry, biplane')
PICTURES = {
    'c47': (1004, 'studio photograph of a scale model of a Douglas DC-3 C-47 transport airplane, entire aircraft '
                  'visible, three quarter view from front left and slightly above, bare polished aluminium skin with '
                  'riveted panel lines, two radial piston engines with three blade propellers, cockpit windscreen, row '
                  'of small square cabin windows, single tall tail fin, landing gear retracted, isolated on a pure '
                  'white background, sharp focus'),
    'mig23': (5003, 'plastic scale model kit of a MiG-21F Fishbed, silver, assembled, whole model visible, three '
                    'quarter view from front and above, nose intake cone, delta wing, on a plain white table, white '
                    'backdrop'),
    'cessna': (4001, 'Cessna 172 Skyhawk small civil aeroplane, whole aircraft, high three quarter view from front '
                     'left, high wing with struts, single propeller, white paint with blue stripe, fixed tricycle '
                     'landing gear, isolated on plain white background, soft flat even lighting, product photo'),
}


def call(path, body=None):
    req = urllib.request.Request(HOST + path, data=json.dumps(body).encode() if body else None,
                                 headers={'Content-Type': 'application/json'})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


def picture(prompt, seed, out):
    graph = {
        '1': ('CheckpointLoaderSimple', {'ckpt_name': 'sd_xl_base_1.0.safetensors'}),
        '2': ('CLIPTextEncode', {'clip': ['1', 1], 'text': prompt}),
        '3': ('CLIPTextEncode', {'clip': ['1', 1], 'text': NEGATIVE}),
        '4': ('EmptyLatentImage', {'width': 1216, 'height': 832, 'batch_size': 1}),
        '5': ('KSampler', {'model': ['1', 0], 'positive': ['2', 0], 'negative': ['3', 0], 'latent_image': ['4', 0],
                           'seed': seed, 'steps': 35, 'cfg': 6.5, 'sampler_name': 'dpmpp_2m', 'scheduler': 'karras',
                           'denoise': 1.0}),
        '6': ('VAEDecode', {'samples': ['5', 0], 'vae': ['1', 2]}),
        '7': ('SaveImage', {'images': ['6', 0], 'filename_prefix': 'mapkit_plane/ref'}),
    }
    sent = call('/prompt', {'prompt': {k: {'class_type': c, 'inputs': i} for k, (c, i) in graph.items()}})
    while True:
        time.sleep(3)
        done = call('/history/' + sent['prompt_id']).get(sent['prompt_id'])
        if done:
            image = done['outputs']['7']['images'][0]
            shutil.copy(OUTPUT / image['subfolder'] / image['filename'], out)
            return


if __name__ == '__main__':
    for name, (seed, prompt) in PICTURES.items():
        picture(prompt, seed, os.path.join(sys.argv[1], name + '.png'))
