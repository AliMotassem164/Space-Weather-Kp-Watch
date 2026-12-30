import * as T from "three";

export function magnetic(planet: T.Group) {
  const loops = new T.Group(),
    wind = new T.Group();
  planet.add(loops);
  planet.parent!.add(wind);
  const additive = {
    transparent: true,
    depthWrite: false,
    blending: T.AdditiveBlending,
  };
  // Compressed sunward lobes and elongated nightside arcs.
  const lines = [-1, 1].flatMap((side) =>
    Array.from({ length: 9 }, (_, i) => {
      const reach = (side < 0 ? 1.25 + i * 0.14 : 1.25 + i * 0.265) * side,
        h = 1.3 + i * 0.099;
      const curve = new T.CatmullRomCurve3(
        [
          [0.28, 0.88],
          [0.62, h * 0.96],
          [reach * side * 0.84, h * 0.84],
          [reach * side, 0],
          [reach * side * 0.84, -h * 0.84],
          [0.62, -h * 0.96],
          [0.28, -0.88],
        ].map(
          ([x, y]) =>
            new T.Vector3(x * side, y, 0.42 * Math.sin(i * 1.7) * Math.abs(x)),
        ),
      );
      const line = new T.Line(
        new T.BufferGeometry().setFromPoints(curve.getPoints(140)),
        new T.LineBasicMaterial({
          ...additive,
          color: i % 3 === 0 ? 0x9777ff : 0x34c6ff,
        }),
      );
      loops.add(line);
      return { curve, line, side, i };
    }),
  );
  const dots = new T.Points(
    new T.BufferGeometry().setAttribute(
      "position",
      new T.Float32BufferAttribute(new Float32Array(lines.length * 3), 3),
    ),
    new T.PointsMaterial({ ...additive, color: 0x99efff, size: 0.029 }),
  );
  loops.add(dots);
  const curtains = [1, -1].flatMap((sign) =>
    Array.from({ length: 4 }, (_, i) => {
      const g = new T.PlaneGeometry(1, 1, 240, 1);
      const m = new T.Mesh(
        g,
        new T.ShaderMaterial({
          ...additive,
          side: T.DoubleSide,
          uniforms: {
            t: { value: 0 },
            k: { value: 0 },
            s: { value: sign },
            layer: { value: i },
          },
          vertexShader: `uniform float t,k,s,layer;varying vec2 v;
   void main(){v=uv;float a=uv.x*6.283185;
    float lat=.27+k*.31+.034*sin(a*6.+t)+.012*layer;
    float h=1.006+uv.y*(.045+.18*k)*(.8+.19*sin(a*29.+t)+.11*sin(a*97.-t));
    vec3 p=vec3(cos(a)*sin(lat),s*cos(lat),sin(a)*sin(lat))*h;
    gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);}`,
          fragmentShader: `varying vec2 v;uniform float t,k;
   void main(){float f=.72+.26*sin(v.x*500.+t*3.+sin(v.x*94.+t)*6.);
   gl_FragColor=vec4(mix(vec3(.005,1.,.27),vec3(.49,.19,1.),v.y),f*(.06+.45*k)*(1.-v.y));}`,
        }),
      );
      planet.add(m);
      return m;
    }),
  );
  const count = 1900;
  const seeds = Array.from({ length: count }, () => [
    Math.random(),
    Math.random() - 0.5,
    Math.random() - 0.5,
    Math.random(),
  ]);
  const pos = new T.BufferAttribute(new Float32Array(count * 6), 3);
  const colors = seeds.flatMap(([, , , c]) => [
    1,
    0.42 + c * 0.45,
    0.12 + c * 0.45,
    0.07,
    0.026,
    0.009,
  ]);
  const streaks = new T.LineSegments(
    new T.BufferGeometry()
      .setAttribute("position", pos)
      .setAttribute("color", new T.Float32BufferAttribute(colors, 3)),
    new T.LineBasicMaterial({ ...additive, vertexColors: true }),
  );
  streaks.frustumCulled = false;
  wind.add(streaks);
  let phase = 0;
  const point = new T.Vector3();
  return (
    t: number,
    k: number,
    show: boolean,
    w: number,
    dt: number,
    low: boolean,
    original: boolean,
    windOpacity: number,
  ) => {
    phase += dt * (0.07 + k * 0.105);
    loops.visible = show;
    if (show) lines.forEach(({ curve, line, side, i }, j) => {
      line.material.opacity =
        0.24 + k * 0.45 + 0.11 * Math.sin(t * 1.7 + i * 0.64);
      line.scale.x = side < 0 ? 1.05 - k * 0.18 : 1 + k * 0.22;
      curve.getPoint((phase + i * 0.135) % 1, point);
      dots.geometry.attributes.position.setXYZ(
        j,
        point.x * line.scale.x,
        point.y,
        point.z,
      );
    });
    if (show) dots.geometry.attributes.position.needsUpdate = true;
    curtains.forEach((m) => {
      m.visible = original;
      if (!original) return;
      m.material.uniforms.t.value = t;
      m.material.uniforms.k.value = k;
    });
    wind.position.copy(planet.position);
    wind.scale.copy(planet.scale);
    const n = Math.floor(count * (0.35 + 0.65 * k) * (low ? 0.55 : 1));
    streaks.geometry.setDrawRange(0, n * 2);
    streaks.material.opacity = (0.53 + k * 0.42) * windOpacity;
    for (let j = 0; j < n; j++) {
      const [a, b, z, c] = seeds[j];
      for (let end = 0; end < 2; end++) {
        const f = ((a + phase * (0.6 + c)) % 1) - end * (0.002 + 0.02 * c * c);
        const x = w * (f * 0.91 - 0.458);
        const y = b * (1.03 + f * 6.4);
        const bend = Math.exp(-Math.pow((x - 0.45) / 1.68, 2));
        pos.setXYZ(
          2 * j + end,
          x,
          y + Math.sign(b) * bend * (1.38 - k * 0.24),
          z * 1.25,
        );
      }
    }
    pos.needsUpdate = true;
  };
}
