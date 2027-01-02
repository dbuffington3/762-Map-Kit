"""Turns the Pixal3D/Trellis 2 template into an API prompt and runs it on one picture.
python -I trellis.py <image> <name> [faces] [texture]"""
import json, sys, time, pathlib, shutil, urllib.request

HOST = "http://127.0.0.1:8188"
COMFY = pathlib.Path(r"D:\Comfy-Desktop\ComfyUI-Installs\ComfyUI\ComfyUI")
TEMPLATE = COMFY / r".venv\Lib\site-packages\comfyui_workflow_templates_json\templates\3d_pixal3d_trellis2_image_to_model.json"


def call(path, body=None):
    req = urllib.request.Request(HOST + path, data=json.dumps(body).encode() if body else None, headers={"Content-Type": "application/json"})
    return json.loads(urllib.request.urlopen(req, timeout=60).read())


info = call("/object_info")
flow = json.loads(TEMPLATE.read_text(encoding="utf-8"))
nodes = {n["id"]: n for n in flow["nodes"]}
links = {l[0]: (l[1], l[2]) for l in flow["links"]}


def source(link):
    node, slot = links[link]
    while nodes[node]["type"] == "Reroute" or nodes[node].get("mode") == 4:
        node, slot = links[next(i["link"] for i in nodes[node]["inputs"] if i.get("link") is not None)]
    return [str(node), slot]


def is_widget(spec):
    kind = spec[0]
    return isinstance(kind, list) or kind in ("INT", "FLOAT", "STRING", "BOOLEAN", "COMBO", "COLOR", "COMFY_DYNAMICCOMBO_V3")


def options_of(spec):
    return spec[1] if len(spec) > 1 else {}


def inputs_of(node):
    values = list(node.get("widgets_values") or [])
    out = {}

    def take(name, spec):
        if not is_widget(spec) or not values:
            return
        value = values.pop(0)
        out[name] = value
        if spec[0] == "INT" and (options_of(spec).get("control_after_generate") or name in ("seed", "noise_seed")) and values and values[0] in ("fixed", "randomize", "increment", "decrement"):
            values.pop(0)
        if spec[0] == "COMFY_DYNAMICCOMBO_V3":
            chosen = next(o for o in options_of(spec)["options"] if o["key"] == value)
            for group in chosen["inputs"].values():
                for sub, sub_spec in group.items():
                    take(f"{name}.{sub}", sub_spec)

    spec = info[node["type"]]["input"]
    for group in ("required", "optional"):
        for name, s in spec.get(group, {}).items():
            take(name, s)
    for i in node.get("inputs", []):
        if i.get("link") is not None:
            out[i["name"]] = source(i["link"])
    return out


image, name = pathlib.Path(sys.argv[1]), sys.argv[2]
texture = 2048
faces = int(next((a[8:] for a in sys.argv if a.startswith("--faces=")), 40000))
shutil.copy(image, pathlib.Path(r"D:\Comfy-Desktop\ComfyUI-Shared\input") / f"mk_{name}{image.suffix}")

# whatever the template last handed to its file writer is the finished model
final = nodes[285]  # the mesh the template saves: textured, normals smoothed
prompt = {}


def need(node_id):
    key = str(node_id)
    if key in prompt:
        return
    node = nodes[node_id]
    prompt[key] = {"class_type": node["type"], "inputs": inputs_of(node)}
    for value in prompt[key]["inputs"].values():
        if isinstance(value, list) and len(value) == 2 and isinstance(value[0], str):
            need(int(value[0]))


mesh = source(final["inputs"][0]["link"])
need(int(mesh[0]))
prompt["save"] = {"class_type": "SaveGLB", "inputs": {"mesh": mesh, "filename_prefix": f"mapkit_plane/{name}"}}
for node in prompt.values():
    if node["class_type"] == "LoadImage":
        node["inputs"] = {"image": f"mk_{name}{image.suffix}"}
    if node["class_type"] == "DecimateMesh":
        node["inputs"]["target_face_count"] = faces
    if node["class_type"] == "PrimitiveBoolean":
        node["inputs"]["value"] = "--trellis" in sys.argv
    if node["class_type"] == "PrimitiveInt":
        node["inputs"]["value"] = texture

sent = call("/prompt", {"prompt": prompt})
if sent.get("node_errors"):
    print(json.dumps(sent["node_errors"])[:2500])
    sys.exit(1)
pid = sent["prompt_id"]
start = time.time()
while True:
    time.sleep(5)
    done = call(f"/history/{pid}").get(pid)
    if done:
        print(done["status"]["status_str"], f"{time.time() - start:.0f}s")
        if done["status"]["status_str"] != "success":
            print(json.dumps(done["status"]["messages"][-1])[:1500])
            sys.exit(1)
        print(json.dumps(done["outputs"].get("save"))[:300])
        break
