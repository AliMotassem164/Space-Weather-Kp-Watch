import * as T from "three";
import type { View } from "./Space";
import { createAurora } from "./aurora";
import { createSolar } from "./solar";
import { createMagnetosphere } from "./magnetosphere";
import { magnetic } from "./field";

export function scene(host: HTMLElement, get: () => View) {
  const renderer = new T.WebGLRenderer({ antialias: true });
  const canvas = renderer.domElement;
  host.append(canvas);
  canvas.style.cssText = "width:100%;height:100%;touch-action:none;cursor:grab";
  const world = new T.Scene(),
    cam = new T.OrthographicCamera(-6, 6, 4, -4, 0.1, 80);
  cam.position.z = 30;
  world.background = new T.Color(0x020611);
  const globe = new T.Group(),
    star = new T.Group();
  world.add(globe, star);
  const loader = new T.TextureLoader();
  let dirty = true;
  const textures = ["day.jpg", "clouds.png", "night.png", "sun.jpg"].map((x) =>
    loader.load("/" + x, () => {
      dirty = true;
    }),
  );
  textures[3].wrapS = textures[3].wrapT = T.RepeatWrapping;
  const time = { value: 0 },
    power = { value: 0 };
  function sphere(parent: T.Group, r: number, shader: string) {
    const material = new T.ShaderMaterial({
      uniforms: {
        time,
        power,
        day: { value: textures[0] },
        cloud: { value: textures[1] },
        night: { value: textures[2] },
        sun: { value: textures[3] },
      },
      vertexShader: `varying vec2 st;varying vec3 n;
    void main(){st=uv;n=normalMatrix*normal;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}`,
      fragmentShader: `varying vec2 st; varying vec3 n;
    uniform sampler2D day,cloud,night,sun;uniform float time,power;
    void main(){vec3 N=normalize(n);float edge=1.-max(N.z,0.);${shader}
    gl_FragColor=vec4(col,1.);}`,
    });
    const m = new T.Mesh(new T.SphereGeometry(r, 96, 64), material);
    parent.add(m);
    return m;
  }
  const earth = sphere(
    globe,
    1,
    `
 float light=smoothstep(-.24,.62,dot(N,normalize(vec3(-1.,.28,.36))));
 vec3 surface=texture2D(day,st).rgb;
 surface=pow(surface,vec3(1.12))*vec3(1.18,1.26,1.44);
 vec4 clouds=texture2D(cloud,vec2(fract(st.x+time*.0009),st.y));
 surface=mix(surface,vec3(1.),clouds.a*clouds.r*.88);
 vec3 col=surface*(.13+light)+vec3(.005,.025,.08);
 col+=texture2D(night,st).rgb*vec3(1.6,1.,.53)*(1.-light);
 col+=vec3(.05,.29,.84)*pow(edge,2.)+vec3(.34,.62,1.)*pow(edge,6.);`,
  );
  const sun = sphere(
    star,
    1,
    `
 vec2 p=st+.002*sin(st.yx*105.+time);
 float f=texture2D(sun,p).r*.6+texture2D(sun,p*2.+time*.003).g*.7;
 vec3 col=vec3(1.25,.42,.055)*pow(f,2.)*(1.+power*.29)+vec3(.4,.06,.0)+vec3(1.,.67,.15)*edge*edge;`,
  );
  // Radial additive halos with animated coronal rays outside the photosphere.
  function glow(group: T.Group, solar: boolean) {
    const mesh = new T.Mesh(
      new T.PlaneGeometry(8, 8),
      new T.ShaderMaterial({
        transparent: true,
        depthWrite: false,
        blending: T.AdditiveBlending,
        uniforms: { power, time },
        vertexShader:
          "varying vec2 p;void main(){p=(uv-.5)*8.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}",
        fragmentShader: `varying vec2 p; uniform float power,time;
   void main(){float r=length(p)-1.;float a=atan(p.y,p.x);float b=sin(17.*a+time+sin(a*31.-time)*2.)*.5+.5;
    vec3 c=${solar ? "vec3(1.,.32,.045)*(.65+power*.6)*(exp(-r*6.)*(.75+b*b)+.34*exp(-r*1.6))+vec3(1.,.7,.14)*exp(-r*38.)" : "vec3(.07,.42,1.)*(exp(-r*22.)+.19*exp(-r*3.))+vec3(.38,.85,1.)*exp(-r*98.)"};
    gl_FragColor=vec4(c,step(0.,r));}`,
      }),
    );
    group.add(mesh);
  }
  glow(star, true);
  glow(globe, false);
  const flares = Array.from({ length: 13 }, (_, i) => {
    const path = new T.CatmullRomCurve3([
      new T.Vector3(0.94, -0.09),
      new T.Vector3(1.09, -0.12),
      new T.Vector3(1.17, 0.02),
      new T.Vector3(0.96, 0.17),
    ]);
    const m = new T.Mesh(
      new T.TubeGeometry(path, 32, 0.007, 5),
      new T.MeshBasicMaterial({
        color: 0xff932d,
        transparent: true,
        blending: T.AdditiveBlending,
      }),
    );
    m.rotation.z = i * 2.4;
    star.add(m);
    return m;
  });
  for (let i = 1; i <= 3; i++) {
    const g = new T.BufferGeometry().setAttribute(
      "position",
      new T.Float32BufferAttribute(
        Array.from({ length: (3400 / i) | 0 }, () => [
          (Math.random() - 0.5) * 34,
          (Math.random() - 0.5) * 17,
          -8,
        ]).flat(),
        3,
      ),
    );
    world.add(
      new T.Points(
        g,
        new T.PointsMaterial({
          size: i * 0.013,
          color: 0xafd5ff,
          transparent: true,
          opacity: 0.17 * i,
        }),
      ),
    );
  }
  const field = magnetic(globe);
  const aurora = createAurora(earth);
  const solar = createSolar(star);
  const magnetosphere = createMagnetosphere(world, star, globe, earth);
  let width = 12,
    last = performance.now(),
    angle = 0,
    tilt = 0.14,
    reset = 0;
  let previous: View | undefined;
  const angles = [
    { angle, tilt },
    { angle, tilt },
  ];
  canvas.onpointerdown = (e) => canvas.setPointerCapture(e.pointerId);
  canvas.onpointermove = (e) => {
    if (canvas.hasPointerCapture(e.pointerId)) {
      dirty = true;
      angle += e.movementX * 0.009;
      tilt = T.MathUtils.clamp(tilt + e.movementY * 0.009, -1, 1);
    }
  };
  const resize = new ResizeObserver(() => {
    if (!host.clientWidth || !host.clientHeight) return;
    dirty = true;
    width = (8 * host.clientWidth) / host.clientHeight;
    cam.left = -width / 2;
    cam.right = width / 2;
    cam.updateProjectionMatrix();
    renderer.setSize(host.clientWidth, host.clientHeight, false);
  });
  resize.observe(host);
  renderer.setAnimationLoop((now) => {
    const v = get();
    if (document.hidden) return;
    if (v.low && now - last < 32) return;
    // Keep one WebGL context across mode switches. Avoid redrawing a paused scene.
    if (previous && previous.live !== v.live) {
      angles[Number(previous.live)] = { angle, tilt };
      ({ angle, tilt } = angles[Number(v.live)]);
    }
    if (v.paused && !dirty && previous === v) {
      last = now;
      return;
    }
    previous = v;
    dirty = false;
    const dt =
      T.MathUtils.clamp((now - last) / 1000, 0, 0.1) *
      (v.paused ? 0 : Math.sqrt(v.speed));
    last = now;
    time.value += dt;
    power.value = v.kp / 9;
    const dpr = Math.min(devicePixelRatio, v.low ? 0.8 : 1.65);
    if (renderer.getPixelRatio() != dpr) renderer.setPixelRatio(dpr);
    if (reset !== v.home) {
      angle = 0;
      tilt = 0.14;
      reset = v.home;
    }
    const scale = Math.min(width * 0.155, 1.77) * v.zoom;
    globe.position.x = width * 0.142;
    star.position.x = -width * 0.316;
    globe.scale.setScalar(scale);
    star.scale.setScalar(scale * 0.548);
    angle += dt * 0.028;
    earth.rotation.y = angle - 1.88;
    globe.rotation.set(tilt, 0, -0.22);
    sun.rotation.y = time.value * 0.048;
    flares.forEach((m, i) => {
      m.scale.x =
        0.92 + (0.09 + power.value * 0.1) * Math.sin(i * 4 + time.value * 0.68);
      m.material.opacity = 0.65 + 0.3 * Math.sin(i + time.value);
    });
    const activity = solar(v, dt, globe.position.distanceTo(star.position) / star.scale.x, dpr);
    const legacyLines = v.fields && (!v.enhanced || v.live);
    field(time.value, power.value, legacyLines, width / scale, dt, v.low, !v.enhanced, activity.windOpacity);
    magnetosphere.update(v, dt, activity);
    aurora(v.enhanced, power.value, dt, v.low, v.live);
    renderer.render(world, cam);
  });
  return () => {
    resize.disconnect();
    renderer.setAnimationLoop(null);
    magnetosphere.dispose();
    world.traverse((o) => {
      if (o instanceof T.Mesh || o instanceof T.Line || o instanceof T.Points) {
        o.geometry.dispose();
        o.material.dispose();
      }
    });
    textures.forEach((t) => t.dispose());
    renderer.dispose();
    canvas.remove();
  };
}
