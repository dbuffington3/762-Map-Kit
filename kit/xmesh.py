"""Read the level compiler's source meshes (text .x) and index files."""
import os
import re

import numpy as np


def read_mesh(path):
    """(vertices Nx3, faces Mx3, vertex normals Nx3 or None, texture name)."""
    text = open(path, encoding='cp1251').read()
    body = text.split('Mesh ', 1)[1].split('{', 1)[1]
    lines = [l.strip() for l in body.split('\n') if l.strip()]
    nv = int(lines[0].strip(';'))
    verts = np.array([l.split(';')[:3] for l in lines[1:nv + 1]], float)
    nf = int(lines[nv + 1].strip(';'))
    faces = np.array([l.split(';')[1].split(',') for l in lines[nv + 2:nv + 2 + nf]], int)
    normals = None
    at = nv + 2 + nf
    if at < len(lines) and lines[at].startswith('MeshNormals'):
        n = int(lines[at + 1].strip(';'))
        normals = np.array([l.split(';')[:3] for l in lines[at + 2:at + 2 + n]], float)
        if n != nv:
            normals = None
    name = re.search(r'TextureFilename\s*{\s*"([^"]*)"', text)
    return verts, faces, normals, name.group(1) if name else ''


def records(src, sub=''):
    """[{'name', 'words', 'file', 'path'}] of the meshes listed in an index.s3p, in order."""
    out = []
    folder = os.path.join(src, sub)
    for line in open(os.path.join(folder, 'index.s3p'), encoding='cp1251'):
        found = re.match(r'\s*(.*?)\s*\b(m\d+\.mesh)\b.*?"([^"]*)"\s*coord=', line)
        if found:
            words, name_file, name = found.groups()
            frames = [os.path.join(folder, f) for f in re.findall(r'\bm\d+\.mesh\b', line.split('"')[0])]
            out.append({'words': words, 'file': name_file, 'name': name, 'path': os.path.join(folder, name_file),
                        'frames': frames, 'line': line})
    return out


def face_normals(verts, faces, vertex_normals=None):
    """Unit normal per face, turned to the side the file's vertex normals point to."""
    a, b, c = (verts[faces[:, k]] for k in range(3))
    n = np.cross(b - a, c - a)
    length = np.linalg.norm(n, axis=1)
    n /= np.maximum(length, 1e-12)[:, None]
    if vertex_normals is not None:
        mean = vertex_normals[faces].sum(axis=1)
        n[(n * mean).sum(axis=1) < 0] *= -1
    return n, length / 2
