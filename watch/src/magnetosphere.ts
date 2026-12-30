import * as T from "three";
import type { View } from "./Space";
import type { SolarFrame } from "./solar";

// Model units are Earth radii. Local +X follows the Sun-to-Earth vector.
// The tail and cap share a cross-section at x = 0.
const parameters = /* glsl */ `
  uniform float nose, span, reach, shockGap, impact, level, clock;
  varying float clearance;
  void projectPoint(vec3 p) {
    vec4 view = modelViewMatrix * vec4(p, 1.);
    float radius = length(modelViewMatrix[1].xyz);
    clearance = length(view.xy - modelViewMatrix[3].xy) / radius;
    gl_Position = projectionMatrix * view;
  }
`;

const surfaceVertex = /* glsl */ `
  uniform float layer;
  varying vec3 shape;
  void main() {
    float u = uv.x;
    float a = uv.y * 6.28318530718;
    vec2 radial = vec2(cos(a), sin(a));
    float x, r;
    vec3 normalLocal;
    if (layer > 1.5) {
      // Gradually narrow the wake, keeping its tangent continuous at the cap.
      x = reach * u;
      r = span * (1. - .44 * smoothstep(0., 1., u));
      normalLocal = normalize(vec3(span * 2.64 * u * (1.-u) / reach, radial));
    } else {
      float angle = u * 1.57079632679;
      float depth = nose + layer * shockGap;
      float height = span + layer * .48;
      x = -depth * cos(angle);
      r = height * sin(angle);
      normalLocal = normalize(vec3(-cos(angle)/depth, radial*sin(angle)/height));
    }
    float facing = abs(normalize(normalMatrix * normalLocal).z);
    shape = vec3(u, radial.x, facing);
    projectPoint(vec3(x, radial*r));
  }`;

const surfaceFragment = /* glsl */ `
  uniform float layer, level, clock, impact;
  varying vec3 shape;
  varying float clearance;
  void main(){
    float u=shape.x;
    float rim=exp(-9.*shape.z);
    // Continue the cap's phase and rim color across the common terminator.
    float path=layer>1.5 ? 1.+u : u;
    float wave=.5+.5*sin(17.*path-2.4*clock+4.*shape.y);
    vec3 blue=mix(vec3(.04,.58,1.),vec3(.42,.96,1.),rim);
    float boundary=.075+.64*rim+.044*wave;
    float alpha;
    vec3 color;
    if(layer>1.5){
      float braid=sin(19.*shape.y+3.*sin(6.*u-clock)+clock);
      float plume=(.055+.07*wave+.03*braid)*(.6+.4*level);
      alpha=mix(boundary,plume+.63*rim,smoothstep(0.,.24,u))*(1.-smoothstep(.39,1.,u));
      color=mix(blue,vec3(.31,.22,.96),smoothstep(0.,.72,u));
    } else if(layer>.5){
      float sweep=exp(-65.*pow(abs(u-fract(.27*clock)),2.));
      alpha=(.043+.48*rim+.09*sweep)*(.7+.53*level+.62*impact)
            *(1.-smoothstep(.44,.78,u));
      color=vec3(.17,.98,.85);
    } else {
      float flare=impact*exp(-5.*u*u)*(1.-u);
      alpha=boundary+.45*flare;
      color=blue+vec3(.15,.15,0.)*flare;
    }
    gl_FragColor=vec4(color,1.9*alpha*smoothstep(1.01,1.14,clearance));
  }`;

// Consecutive loops reverse direction at the shared polar anchor so each
// family of field lines can use a single line strip.
function strands() {
  const values: number[] = [];
  for (const index of [0, 4, 2, 1, 3, 5]) {
    const reverse = values.length / (97 * 3) % 2;
    for (let j = 0; j <= 96; j++) {
      const t = reverse ? 1 - j / 96 : j / 96;
      values.push(Math.sin(Math.PI*t), -Math.cos(Math.PI*t), index / 5);
    }
  }
  return new T.BufferGeometry().setAttribute("position", new T.Float32BufferAttribute(values, 3));
}

const lineVertex = /* glsl */ `
  uniform float night;
  uniform vec3 pole;
  varying vec2 arc;
  void main(){
    float s=position.x, h=position.y, band=position.z;
    float d=mix(-mix(1.065, nose*.975, band), mix(1.2,reach*.89,band), night);
    // The ends follow the magnetic poles. The equatorial apex stays aligned
    // with the wind even as the user drags the globe.
    float x=d*pow(max(0.,s),2.+1.4*night);
    float height=(.57+.84*band)*span/1.96;
    vec3 p=vec3(x,h*(1.035+height*s),(.46*band-.23)*s);
    p += (pole-vec3(0.,1.,0.))*h*pow(abs(h),7.);
    p *= max(1.,1.027/length(p));
    arc=vec2(h,band);
    projectPoint(p);
  }`;

const lineFragment = /* glsl */ `
  uniform float night, clock, level, impact;
  varying vec2 arc;
  varying float clearance;
  void main(){
    float pulse=.5+.5*cos(6.*arc.x+arc.y*5.+clock*(night*2.-1.)*2.);
    float beam=pow(pulse,10.);
    vec3 ion=mix(vec3(.08,.68,1.), vec3(.52,.38,1.), arc.y*.63+night*.32);
    float opacity=.25+.17*level+.45*beam+.14*impact;
    gl_FragColor=vec4(ion+vec3(.38*beam),opacity*smoothstep(1.01,1.16,clearance));
  }`;

export function createMagnetosphere(world: T.Scene, star: T.Group, globe: T.Group, earth: T.Mesh) {
  const group = new T.Group();
  world.add(group);
  const axis = new T.Vector3(1,0,0), away = new T.Vector3();
  const inverse = new T.Quaternion(), pole = new T.Vector3();
  const shared = {
    nose: { value: 0 }, span: { value: 0 }, reach: { value: 0 },
    shockGap: { value: 0 }, impact: { value: 0 }, level: { value: 0 },
    clock: { value: 0 }, pole: { value: pole },
  };
  const common = {
    transparent: true, depthWrite: false, depthTest: true,
    blending: T.AdditiveBlending,
  };
  const grid = new T.PlaneGeometry(1, 1, 24, 48);
  const economy = new T.PlaneGeometry(1, 1, 14, 28);
  function shell(layer: number) {
    const mesh = new T.Mesh(grid, new T.ShaderMaterial({
      ...common, uniforms: { ...shared, layer: { value: layer } },
      vertexShader: parameters + surfaceVertex, fragmentShader: surfaceFragment,
      // The UV sweep winds inward. Draw only the exterior to avoid shading
      // both halves of the transparent shell over the same pixels.
      side: T.BackSide,
    }));
    mesh.frustumCulled = false;
    group.add(mesh);
    return mesh;
  }
  const cap = shell(0), shock = shell(1), tail = shell(2);
  const surfaces = [cap, shock, tail];
  const paths = strands();
  function field(night: number) {
    const line = new T.Line(paths, new T.ShaderMaterial({
      ...common, uniforms: { ...shared, night: { value: night } },
      vertexShader: parameters + lineVertex, fragmentShader: lineFragment,
    }));
    line.frustumCulled = false;
    group.add(line);
    return line;
  }
  const dayside = field(0), nightside = field(1);
  group.visible = false;
  let reset = -1;
  function update(v: View, dt: number, solar: SolarFrame) {
    const options = v.magnet;
    const enabled = v.enhanced && !v.live && options.enabled;
    const restart = !group.visible || reset !== v.solar.reset;
    group.visible = enabled;
    if (!enabled) return;
    reset = v.solar.reset;
    group.position.copy(globe.position);
    group.scale.copy(globe.scale);
    const distance = away.subVectors(globe.position, star.position).length() / globe.scale.x;
    group.quaternion.setFromUnitVectors(axis, away.normalize());
    inverse.copy(group.quaternion).invert();
    pole.set(.09,1,0).normalize().applyQuaternion(earth.quaternion)
      .applyQuaternion(globe.quaternion).applyQuaternion(inverse);

    // Schematic response only. Kp is not a solar-wind pressure measurement.
    const target = .84 * v.kp / 9 + .16 * solar.activity;
    const level = shared.level.value = restart ? target :
      T.MathUtils.damp(shared.level.value, target, 4.8, dt);
    // At maximum zoom the original scene enlarges both bodies in place.
    // Fit the quiet and storm envelopes into the remaining space together.
    const room = distance - star.scale.x/globe.scale.x - .04;
    const fit = T.MathUtils.clamp((room - 1.1) / 1.49, .09, 1);
    const base = 1.1 + (1.06 - .81 * level) * fit;
    const gap = (.43 - .14 * level) * fit;
    // Compare the moving outer plasma shell with the sunward shock in Earth radii.
    const front = solar.front / globe.scale.x;
    const contact = T.MathUtils.smoothstep(base + gap - front, -.12, .38) * solar.envelope;
    const hit = shared.impact.value = restart ? 0 :
      T.MathUtils.damp(shared.impact.value, contact, 7, dt);
    shared.shockGap.value = gap;
    shared.nose.value = base - .17*hit*fit;
    shared.span.value = 2.02 - .29*level - .04*hit;
    shared.reach.value = 2.85 + 2.28*level + .25*hit;
    shared.clock.value += dt * (.61 + level + .42*hit);

    cap.visible = options.boundary;
    shock.visible = options.shock;
    tail.visible = options.tail;
    dayside.visible = v.fields;
    nightside.visible = v.fields && options.tail;
    for (const mesh of surfaces) mesh.geometry = v.low ? economy : grid;
    paths.setDrawRange(0, (v.low ? 3 : 6) * 97);
  }
  // The scene traversal disposes attached objects. Release the inactive grid too.
  return { update, dispose: () => (cap.geometry === grid ? economy : grid).dispose() };
}
