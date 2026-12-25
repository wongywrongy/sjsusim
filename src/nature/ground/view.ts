/**
 * Ground chunks as three.js meshes: one geometry and one draw call per chunk, all with one material.
 * Vertices are 20 bytes: position (3 floats), normal (4 signed bytes) and the surface bytes
 * (id, edge weight, flags, spare). Indices are 16-bit where a chunk allows it.
 */
import { Box3, BufferAttribute, BufferGeometry, Group, type Material, Mesh, Sphere, Vector3 } from 'three';
import type { GroundChunk, GroundMesh } from './mesh';

export interface GroundClip {
  x: number;
  z: number;
  /** Meters. Chunks that do not touch this circle are left out. */
  radius: number;
}

export interface GroundView {
  group: Group;
  chunks: number;
  triangles: number;
  vertices: number;
  /** Bytes of vertex and index data on the GPU. */
  geometryBytes: number;
  dispose(): void;
}

function touches(c: GroundChunk, clip: GroundClip): boolean {
  const dx = Math.max(c.min[0] - clip.x, 0, clip.x - c.max[0]);
  const dz = Math.max(c.min[2] - clip.z, 0, clip.z - c.max[2]);
  return dx * dx + dz * dz <= clip.radius * clip.radius;
}

export function createGroundView(mesh: GroundMesh, material: Material, clip: GroundClip | null = null): GroundView {
  const group = new Group();
  group.name = 'nature:ground';
  let triangles = 0;
  let vertices = 0;
  let geometryBytes = 0;
  const geometries: BufferGeometry[] = [];
  for (const c of mesh.chunks) {
    if (clip && !touches(c, clip)) continue;
    const count = c.positions.length / 3;
    const g = new BufferGeometry();
    g.setAttribute('position', new BufferAttribute(c.positions, 3));
    // four bytes per vertex keep the buffer aligned; the shader reads xyz
    g.setAttribute('normal', new BufferAttribute(c.normals, 4, true));
    g.setAttribute('aSurf', new BufferAttribute(c.surf, 4, false));
    const index = count <= 65535 ? new Uint16Array(c.indices) : c.indices;
    g.setIndex(new BufferAttribute(index, 1));
    const min = new Vector3(c.min[0], c.min[1], c.min[2]);
    const max = new Vector3(c.max[0], c.max[1], c.max[2]);
    g.boundingBox = new Box3(min, max);
    g.boundingSphere = g.boundingBox.getBoundingSphere(new Sphere());
    const m = new Mesh(g, material);
    m.name = `ground:${c.ix},${c.iz}`;
    m.receiveShadow = true;
    m.castShadow = false;
    m.matrixAutoUpdate = false;
    group.add(m);
    geometries.push(g);
    triangles += c.indices.length / 3;
    vertices += count;
    geometryBytes += c.positions.byteLength + c.normals.byteLength + c.surf.byteLength + index.byteLength;
  }
  group.matrixAutoUpdate = false;
  return {
    group,
    chunks: geometries.length,
    triangles,
    vertices,
    geometryBytes,
    dispose() {
      group.removeFromParent();
      for (const g of geometries) g.dispose();
      geometries.length = 0;
    },
  };
}
