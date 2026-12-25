// Known faults for `check-pictures.mjs --plant`: added to the running page only, to prove that every detector still works.
// Next to them stand things that are fine (`fine`), to prove that the detectors don't cry wolf.
// Runs in the page, so it may use nothing from outside. Returns what it planted and what the report has to say about it.
export function plant() {
  const { T } = window.__qa;
  const { scene, groundAt } = window.__game.ctx;
  const group = new T.Group();
  group.name = 'planted';
  const mat = (color, extra = {}) => new T.MeshStandardMaterial({ color, roughness: 0.9, ...extra });
  const box = (w, h, d) => new T.BoxGeometry(w, h, d);
  const add = (name, geometry, material, x, up, z) => {
    const m = new T.Mesh(geometry, material);
    m.name = name;
    m.position.set(x, groundAt(x, z) + up, z);
    group.add(m);
    return m;
  };

  // Around the Tower Hall lawn viewpoint at (-43.5, 40), which looks north-east.
  add('planted floating box', box(2, 2, 2), mat(0xd02020), -30, 3, 24);
  // Two panels in exactly the same plane with different colours.
  const a = add('planted panel A', new T.PlaneGeometry(6, 4), mat(0xf0f0f0, { side: T.DoubleSide }), -34, 2, 14);
  const b = add('planted panel B', new T.PlaneGeometry(5, 3), mat(0x202060, { side: T.DoubleSide }), -34, 2, 14);
  a.rotation.y = b.rotation.y = Math.PI / 5;
  a.position.y = b.position.y;
  // A pure black block and a lamp that burns out the picture.
  add('planted black block', box(5, 5, 5), new T.MeshBasicMaterial({ color: 0x000000 }), -22, 2.4, 34);
  add('planted glare', box(4, 4, 4), new T.MeshBasicMaterial({ color: new T.Color(60, 60, 60) }), -45, 1.9, 20);
  // Benches as instances: one right, one sunk by most of its height, one buried.
  const benches = new T.InstancedMesh(box(1.6, 0.8, 0.5).translate(0, 0.4, 0), mat(0x996633), 3);
  benches.name = 'planted benches';
  [[-40, 0, 34], [-41, -0.6, 36], [-39, -2, 36]].forEach(([x, up, z], i) => benches.setMatrixAt(i, new T.Matrix4().makeTranslation(x, groundAt(x, z) + up, z)));
  group.add(benches);
  // A material whose texture never got a picture.
  const empty = new T.Texture();
  empty.name = 'planted_missing.png';
  add('planted poster', new T.PlaneGeometry(1, 1), mat(0xffffff, { map: empty, side: T.DoubleSide }), -44, 0.5, 30);
  // A house on the steepest 12 m of the campus, level with its highest corner: the other walls end in the air.
  let steep = null;
  for (let x = -240; x <= 540; x += 4) for (let z = -300; z <= 240; z += 4) {
    const g = [[-6, -6], [6, -6], [6, 6], [-6, 6]].map(([u, v]) => groundAt(x + u, z + v));
    const drop = Math.max(...g) - Math.min(...g);
    if (!steep || drop > steep.drop) steep = { drop, x, z, top: Math.max(...g) };
  }
  const house = new T.Mesh(box(12, 3, 12), mat(0xc0a080));
  house.name = 'planted hanging house';
  house.position.set(steep.x, steep.top - 0.05 + 1.5, steep.z);
  group.add(house);

  // Streamed tiles let go of their vertices once the GPU has them, and refuse raycasts. One hangs in the air, one stands.
  const streamed = (name, x, up, z) => {
    const m = add(name, box(2, 2, 2), mat(0xa040c0), x, up, z);
    for (const a of [...Object.values(m.geometry.attributes), m.geometry.index]) a.onUpload(() => { a.array = new a.array.constructor(0); });
    m.raycast = () => {};
    return m;
  };
  streamed('planted streamed box', -26, 4, 26);
  streamed('planted standing tile', -50, 1, 34);
  // Trees as instances: trunks and crowns are separate meshes. The third crown has lost its trunk.
  const trunks = new T.InstancedMesh(new T.CylinderGeometry(0.15, 0.2, 3, 8).translate(0, 1.5, 0), mat(0x604020), 3);
  const crowns = new T.InstancedMesh(new T.IcosahedronGeometry(1.4, 1).translate(0, 4, 0), mat(0x208030), 3);
  trunks.name = 'planted trunks';
  crowns.name = 'planted crowns';
  [[-52, 24], [-56, 28], [-24, 40]].forEach(([x, z], i) => {
    const at = new T.Matrix4().makeTranslation(x, groundAt(x, z) - 0.05, z);
    crowns.setMatrixAt(i, at);
    trunks.setMatrixAt(i, i < 2 ? at : new T.Matrix4().makeScale(0, 0, 0)); // how instances are hidden
  });
  group.add(trunks, crowns);

  // These are all right and must not be reported.
  const fine = ['planted trunks', 'planted crowns #[01]', 'planted standing tile', 'planted grounded box', 'planted post', 'planted sign', 'planted canopy', 'planted note', 'planted balloon'];
  add('planted grounded box', box(2, 2, 2), mat(0x20a020), -36, 1, 22);
  add('planted post', box(0.1, 3, 0.1), mat(0x888888), -38, 1.5, 30); // stands on the ground
  add('planted sign', box(1.5, 0.5, 0.04), mat(0x3030d0), -38, 2.6, 30.07); // touches only the post
  for (const [u, v] of [[-2, -1], [2, -1], [2, 1], [-2, 1]]) add('planted post', box(0.08, 3, 0.08), mat(0x888888), -28 + u, 1.5, 16 + v);
  add('planted canopy', box(6, 0.1, 4), mat(0xe0e0e0), -28, 3.04, 16).position.y = groundAt(-28, 16) + 3.04; // lies on four posts, with its middle
  add('planted wall', box(3, 2.5, 0.2), mat(0xd0c0b0), -48, 1.25, 26);
  add('planted note', new T.PlaneGeometry(1, 1), mat(0x802020), -48, 1.6, 26.13); // 3 cm in front of a wall: no fight
  add('planted balloon', new T.SphereGeometry(0.5), mat(0xff8800), -33, 6, 30).userData.floats = true;

  scene.add(group);
  scene.updateMatrixWorld(true);
  console.error('planted console error');
  return {
    faults: [
      { what: 'a box floating 2 m above the lawn', expect: 'floating [12]\\.\\d+ m .*planted floating box', key: 'float:' },
      { what: 'a streamed box in the air, its vertices only on the GPU', expect: 'floating [23]\\.\\d+ m .*planted streamed box', key: 'float:' },
      { what: 'a tree crown without its trunk', expect: 'floating 2\\.\\d+ m .*planted crowns #2', key: 'float:' },
      { what: 'two panels in the same plane', expect: 'planted panel', key: 'flicker:' },
      { what: 'a pure black block', expect: 'pure black: planted / planted black block', key: 'black:' },
      { what: 'a blown-out block', expect: 'blown out: planted / planted glare', key: 'blown out:' },
      { what: 'a bench sunk by 60 cm', expect: 'sunk into the ground.*planted benches', key: 'sunk' },
      { what: 'a buried bench', expect: 'completely under the ground.*planted benches', key: 'buried' },
      { what: `a house whose far wall ends ${steep.drop.toFixed(1)} m above the ground`, expect: 'a wall ends .*planted hanging house', key: 'gap:' },
      { what: 'a texture without a picture', expect: 'missing texture: planted / planted poster', key: 'texture:' },
      { what: 'a console error', expect: 'planted console error', key: 'shot:' },
    ],
    fine,
  };
}
