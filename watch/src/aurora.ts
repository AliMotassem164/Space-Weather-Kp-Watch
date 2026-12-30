import * as T from "three";

// A spherical footprint and three folded curtains per hemisphere. The fourth,
// taller veil scatters light above the oval. All five share one instanced draw.
const vertex = /* glsl */ `
  attribute vec2 band;
  uniform float phase, k, lag;
  varying vec4 coords;
  varying vec3 light;

  void main() {
    float pole = band.x;
    float layer = band.y;
    float a = uv.x * 6.28318530718;
    float h = uv.y;
    float p = clamp(k + lag, 0., 1.);
    float storm = smoothstep(.43, 1., p);
    float q = a + pole * .68;
    // Periodic harmonics keep the seam at longitude zero closed.
    float fold = sin(3.*q + phase*.45 + .65*sin(5.*q - phase*.37));
    float ripple = sin(9.*q - phase*.68 + fold*1.8);
    float drift = sin(2.*q + phase*.27) + .4*ripple;
    float oval = .255 + .39*p + .055*storm
               + (.021 + .032*p) * (fold + .42*ripple + .5*drift);
    float spread = .032 + .10*p;
    float shell = 1.008;
    float weight = 1.;
    if (layer < -.5) {
      // Diffuse emission along the spherical base of the curtains.
      oval += (h-.5)*spread*2.8;
    } else {
      float bend = sin(6.*q + layer*1.4 - phase*.61 + ripple);
      oval += layer * spread * (.52 + .16*bend)
            + .011*sin(19.*q + phase*.81 + layer + fold*2.)
            + h * (.014*bend - .052*p);
      float height = (.065 + .215*p + .045*storm)
                   * (.83 + .15*drift + .08*bend);
      shell += h * height;
      if (layer > 1.5) {
        oval -= spread*1.52;
        shell += h * height * .30;
        weight = .35;
      } else if (layer > .5) {
        weight = .65;
      } else if (layer < -.01) {
        weight = .52;
      }
    }
    vec3 dir = vec3(cos(a)*sin(oval), pole*cos(oval), sin(a)*sin(oval));
    vec3 normalView = normalMatrix * dir;
    float day = smoothstep(-.35,.65,dot(normalize(normalView),normalize(vec3(-1.,.28,.36))));
    coords = vec4(q,h,layer,p);
    light = vec3(weight*(1.-.42*day), fold, ripple);
    gl_Position = projectionMatrix * modelViewMatrix * vec4(dir*shell,1.);
  }`;

const fragment = /* glsl */ `
  uniform float phase;
  varying vec4 coords;
  varying vec3 light;
  void main() {
    float a = coords.x, h = coords.y, layer = coords.z, p = coords.w;
    float strong = smoothstep(.35,.65,p);
    float storm = smoothstep(.64,1.,p);
    float intensity = .025 + .095*p + .95*smoothstep(.20,.76,p) + .24*storm;
    float flow = 4.*a + phase*.72 + light.y + layer*.81;
    float wave = .5+.5*sin(flow + .75*light.z);
    float arc = .38 + .62*smoothstep(.04,.91,wave);
    float hue = .5+.5*sin(3.*a-phase*.31+layer*.94);
    vec3 green = vec3(.035,1.57,.37);
    vec3 cyan = vec3(.055,1.06,1.23);
    vec3 violet = mix(vec3(.37,.27,1.62),vec3(1.04,.25,1.48),hue);
    vec3 color = mix(green,cyan,.08 + .47*hue);
    float alpha;
    if (layer < -.5) {
      float d = (h-.5)*2.;
      alpha = .49*exp(-5.*d*d)*(1.-smoothstep(.78,1.,abs(d)));
      color = mix(color,cyan,.23);
    } else {
      // Filter fine rays on small globes, keeping movement continuous at low resolution.
      float rays = 72.*a + 3.*light.z + 2.*sin(13.*a - phase) - phase*1.5;
      float detail = 1.-smoothstep(1.,3.1,fwidth(rays));
      float grain = .53+.30*sin(rays)+.17*sin(2.*rays+flow);
      float threads = mix(.55,grain,detail);
      float top = .55 + .30*threads + .15*wave;
      float taper = 1.-smoothstep(.16,top,h);
      float base = smoothstep(0.,.11,h);
      float fringe = .5+.5*sin(22.*a + light.z*2. + phase + layer);
      alpha = base*taper*(.52 + .60*threads)*(.75 + .25*fringe);
      color = mix(color,cyan,smoothstep(.08,.48,h)*.58);
      color = mix(color,violet,strong*smoothstep(.18-.06*storm,.52,h+.09*fringe));
      color += vec3(.08,.42,.09)*exp(-125.*(h-.15)*(h-.15));
    }
    gl_FragColor=vec4(color,clamp(alpha*intensity*arc*light.x,0.,.92));
  }`;

export function createAurora(earth: T.Mesh) {
  const grid = new T.PlaneGeometry(1, 1, 240, 2);
  const geometry = new T.InstancedBufferGeometry();
  geometry.setIndex(grid.index);
  geometry.setAttribute("position", grid.attributes.position);
  geometry.setAttribute("uv", grid.attributes.uv);
  // Pair north and south so the low-GPU draw can stop after the first three pairs.
  const layers = [-2, 0, 1, -0.45, 2];
  const bands = layers.flatMap((layer) => [1, layer, -1, layer]);
  geometry.setAttribute(
    "band",
    new T.InstancedBufferAttribute(new Float32Array(bands), 2),
  );
  geometry.boundingSphere = new T.Sphere(new T.Vector3(), 1.6);
  const uniforms = { k: { value: 0 }, lag: { value: 0 }, phase: { value: 0 } };
  const material = new T.ShaderMaterial({
    vertexShader: vertex,
    fragmentShader: fragment,
    uniforms,
    transparent: true,
    depthTest: true,
    depthWrite: false,
    side: T.DoubleSide,
    forceSinglePass: true,
    blending: T.CustomBlending,
    blendSrc: T.SrcAlphaFactor,
    blendDst: T.OneMinusSrcAlphaFactor,
  });
  const mesh = new T.Mesh(geometry, material);
  mesh.name = "Polar curtains";
  mesh.renderOrder = 2;
  earth.add(mesh);
  let strength = 0;
  let initialized = false;
  let live = false;
  // The scene owns disposal of this mesh and drives it from its single frame loop.
  return (
    enabled: boolean,
    target: number,
    dt: number,
    low: boolean,
    isLive: boolean,
  ) => {
    mesh.visible = enabled;
    if (!enabled) {
      initialized = false;
      return;
    }
    // Never blend a simulated reading into Live, or vice versa.
    if (!initialized || live !== isLive) strength = target;
    initialized = true;
    live = isLive;
    strength = T.MathUtils.damp(strength, target, 6.5, dt);
    uniforms.k.value = target;
    uniforms.lag.value = strength - target;
    // Integrating velocity avoids a phase jump when the slider moves.
    uniforms.phase.value +=
      dt * (0.38 + 1.04 * strength + strength * strength * 0.55);
    geometry.instanceCount = low ? 6 : bands.length / 2;
  };
}
