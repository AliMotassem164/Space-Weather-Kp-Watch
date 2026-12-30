import * as T from "three";
import type { View } from "./Space";

// Local units are solar radii. The simulation controls visibility and the
// existing scene clock drives every effect, including one-shot events.
const common = /* glsl */ `
  uniform float activity, flowTime, distanceToEarth;
`;

// Multiple independent ribbons in one indexed draw. x is path progress,
// y is cross-section and z selects a strand. Positions are built on the GPU.
function ribbons(count: number, steps: number) {
  const data = [], indices = [];
  for (let i = 0; i < count; i++) {
    for (let j = 0; j <= steps; j++) {
      const n = data.length / 3;
      data.push(j / steps, -1, i, j / steps, 1, i);
      if (j) indices.push(n - 2, n - 1, n, n, n - 1, n + 1);
    }
  }
  const geometry = new T.BufferGeometry();
  geometry.setAttribute("position", new T.Float32BufferAttribute(data, 3));
  geometry.setIndex(indices);
  return geometry;
}

const additive = {
  transparent: true,
  blending: T.AdditiveBlending,
  depthWrite: false,
  depthTest: true,
  forceSinglePass: true,
  side: T.DoubleSide,
};

// A tilted arcade with two footpoints just inside the visible limb.
// Different rise times and curvatures separate the braided strands.
const flareVertex = /* glsl */ `
  uniform float flareAge;
  varying vec3 arc;
  void main(){
    float u=position.x, side=position.y, strand=position.z;
    float theta=3.141593*u;
    float bow=sin(theta);
    float rise=1.-pow(1.-flareAge,4.);
    float lift=(.38+.64*activity)*rise*(1.-.24*flareAge);
    float braid=sin(11.*u+strand*1.73-9.*flareAge);
    float reach=lift*(1.-strand*.055+.047*braid);
    float radius=.945+bow*reach;
    float foot=.23+.12*rise+.02*cos(strand);
    float lateral=-cos(theta)*(foot+.15*bow*rise)+bow*(.027*braid+.12*rise);
    vec2 across=normalize(vec2(sin(theta)*foot,-cos(theta)*reach));
    float width=strand<.5 ? .137 : .042;
    vec3 p=vec3(vec2(radius,lateral)+side*across*width,
                .192+bow*(.13+.09*cos(strand+theta)));
    arc=position;
    gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
  }`;
const flareFragment = /* glsl */ `
  uniform float flareAge;
  varying vec3 arc;
  void main(){
    float u=arc.x, d=abs(arc.y);
    float life=smoothstep(0.,.085,flareAge)*(1.-smoothstep(.43,1.,flareAge));
    float pulse=.62+.38*cos(21.*u-19.*flareAge+arc.z);
    float core=exp(-24.*d*d);
    float foot=exp(-18.*min(u,1.-u));
    vec3 hot=mix(vec3(1.,.11,.018),vec3(1.,.79,.29),core);
    hot+=vec3(.6,.7,1.)*(foot+.36*core*pulse);
    float alpha=(.36*exp(-4.*d*d)+core)*(.54+.46*pulse);
    if(arc.z<.5){ hot=vec3(1.,.13,.015); alpha=.82*exp(-4.*d*d); }
    gl_FragColor=vec4(hot,life*alpha*(.52+.68*activity));
  }`;

// Sparse radial ejecta. Each point shades its own tapering tail along
// the projected tangent, without retaining a history of particle positions.
const particleVertex = /* glsl */ `
  uniform float pixelScale;
  varying vec3 trail;
  void main(){
    float seed=position.z;
    float f=fract(position.x+flowTime*(.13+.26*seed));
    float a=position.y*6.283185+f*.34+.13*sin(5.*f+position.x*24.);
    float r=.99+f*(1.6+2.6*seed);
    float z=.32*sin(position.x*62.);
    vec2 dir=vec2(cos(a),sin(a));
    float da=.34+.65*cos(5.*f+position.x*24.);
    vec2 tangent=normalize(dir*(1.6+2.6*seed)+r*da*vec2(-dir.y,dir.x));
    trail=vec3(tangent,smoothstep(0.,.07,f)*(1.-smoothstep(.34,1.,f)));
    gl_PointSize=pixelScale*(4.5+9.*seed);
    gl_Position=projectionMatrix*modelViewMatrix*vec4(dir*r,z*r,1.);
  }`;
const particleFragment = /* glsl */ `
  varying vec3 trail;
  void main(){
    vec2 q=(gl_PointCoord-.5)*vec2(1.,-1.);
    float x=dot(q,trail.xy)-.19;
    float y=dot(q,vec2(-trail.y,trail.x));
    float shape=exp(-320.*y*y-max(x,0.)*max(x,0.)*210.+min(x,0.)*5.);
    float glow=exp(-46.*(x*x+y*y));
    vec3 col=vec3(1.,.39,.09)*(.43*glow+shape)+vec3(.7,.68,.42)*glow*shape;
    gl_FragColor=vec4(col,trail.z*(.29+.68*activity)*(1.-smoothstep(.39,.5,length(q))));
  }`;

// Streams diverge from a small patch of the photosphere. Advect luminous
// knots down the curves without translating the source or crossing Earth.
const windVertex = /* glsl */ `
  varying vec3 path;
  void main(){
    float u=position.x, i=position.z;
    float lane=mod(i,5.)-2.;
    float phase=flowTime*.9+i*3.7;
    float x=mix(.72,distanceToEarth-.92,u);
    float y=lane*(.16+u*.83)+.09*sin(phase+u*6.)+
      u*.23*sin(u*9.-flowTime+lane)+.12*sin(4.*u-flowTime*.65+i*.17);
    float width=i<5. ? .117 : .029;
    y+=width*position.y*(1.+u);
    float z=.28*cos(i*2.)-.38*u;
    gl_Position=projectionMatrix*modelViewMatrix*vec4(x,y,z,1.);
    path=position;
  }`;
const windFragment = /* glsl */ `
  varying vec3 path;
  void main(){
    float u=path.x, i=path.z;
    float f=fract(3.2*u-flowTime*(.63+.05*mod(i,7.))+i*.373);
    float knot=exp(-47.*(f-.5)*(f-.5));
    float fade=smoothstep(0.,.14,u)*(1.-smoothstep(.54,1.,u));
    float glow=exp(-5.*path.y*path.y);
    vec3 color=mix(vec3(1.,.28,.05),vec3(1.,.79,.43),knot);
    float brightness=i<5. ? .34 : .65;
    gl_FragColor=vec4(color,glow*fade*(.16+.84*knot)*brightness*(.22+.78*activity));
  }`;

// Turbulence is evaluated in continuous sphere coordinates, including the seam.
const bubbleVertex = /* glsl */ `
  uniform float cmeAge, shell;
  varying vec3 surface;
  varying float rim;
  void main(){
    vec3 n=normal;
    float t=cmeAge*12.;
    float wave=sin(6.*n.y+2.*n.z+t)+.45*sin(11.*n.x-13.*n.z-t);
    vec3 p=n*(1.+.047*wave);
    surface=n;
    rim=abs(n.z);
    gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.);
  }`;
const bubbleFragment = /* glsl */ `
  uniform float cmeAge, shell;
  varying vec3 surface;
  varying float rim;
  void main(){
    float t=cmeAge*9.+shell;
    vec3 p=surface;
    float curl=sin(7.*p.y+t+sin(6.*p.x-t))+sin(8.*p.z-t+p.y*5.);
    float filament=.5+.5*sin(31.*p.z+5.*curl+8.*p.x+t);
    float density=.48+.26*curl+.32*filament*filament;
    float edge=exp(-4.8*rim);
    float front=smoothstep(-.95,.73,p.x);
    float light=(.12+.65*edge+.31*filament*filament)*(.34+.56*density);
    float life=smoothstep(0.,.12,cmeAge)*(1.-smoothstep(.61,1.,cmeAge));
    vec3 col=mix(vec3(1.,.085,.015),vec3(1.,.77,.21),clamp(light+.13*front,0.,1.));
    gl_FragColor=vec4(col,life*light*(.26+.74*front)*(.56+.63*activity));
  }`;

// Current leading edge in scene units from Earth's center. No event timers
// outside this renderer and no coupling to the data processing pipeline.
export type SolarFrame = {
  activity: number;
  front: number;
  envelope: number;
  windOpacity: number;
};

export function createSolar(star: T.Group) {
  const frame: SolarFrame = { activity: 0, front: Infinity, envelope: 0, windOpacity: 1 };
  const group = new T.Group();
  star.add(group);
  const uniforms = {
    flowTime: { value: 0 }, activity: { value: 0 },
    distanceToEarth: { value: 0 }, pixelScale: { value: 1 },
  };
  function shader(vertex: string, fragment: string, extra = {}) {
    return new T.ShaderMaterial({
      ...additive, uniforms: { ...uniforms, ...extra },
      vertexShader: common + vertex,
      fragmentShader: common + fragment,
    });
  }
  function attach<M extends T.Mesh | T.Points>(object: M) {
    // Vertex positions are procedural and extend beyond the input bounds.
    object.frustumCulled = false;
    group.add(object);
    return object;
  }

  const seeds = new Float32Array(900 * 3);
  for (let i = 0; i < seeds.length; i += 3) {
    seeds[i] = (i * .41421356) % 1;
    seeds[i + 1] = (i * .61803399) % 1;
    seeds[i + 2] = (i * .73205081) % 1;
  }
  const particles = attach(new T.Points(
    new T.BufferGeometry().setAttribute("position", new T.BufferAttribute(seeds, 3)),
    shader(particleVertex, particleFragment),
  ));
  const streams = attach(new T.Mesh(ribbons(25, 56), shader(windVertex, windFragment)));
  const geometry = ribbons(8, 56);
  const flares = Array.from({ length: 3 }, () => {
    const age = { value: 1 };
    const mesh = attach(new T.Mesh(geometry, shader(flareVertex, flareFragment, { flareAge: age })));
    return { mesh, age };
  });
  const cmeAge = { value: 1 };
  const bubble = new T.SphereGeometry(1, 48, 32);
  const shells = [1, .87, .72].map((scale, i) => {
    const mesh = attach(new T.Mesh(bubble, shader(bubbleVertex, bubbleFragment, {
      cmeAge, shell: { value: i * 1.9 },
    })));
    return { mesh, scale };
  });

  let lastFlare = 0, lastCme = 0, lastReset = 0;
  group.visible = false;
  return (v: View, dt: number, distance: number, dpr: number) => {
    const state = v.solar;
    const enabled = v.enhanced && !v.live && state.enabled && state.intensity > 0;
    const target = (.23 + .77 * v.kp / 9) * state.intensity / 100;
    if (!enabled || lastReset !== state.reset || !group.visible) {
      for (const flare of flares) flare.age.value = 1;
      cmeAge.value = 1;
      uniforms.activity.value = target;
      uniforms.flowTime.value = 0;
      lastReset = state.reset;
    }
    group.visible = enabled;
    if (enabled && state.flare !== lastFlare && state.flare > 0) {
      const index = state.flare - 1;
      const flare = flares[index % flares.length];
      flare.age.value = 0;
      flare.mesh.rotation.z = .79 + index * 2.39996;
    }
    if (enabled && state.cme !== lastCme && state.cme > 0) cmeAge.value = 0;
    lastFlare = state.flare;
    lastCme = state.cme;
    if (!enabled) {
      frame.activity = frame.envelope = 0;
      frame.front = Infinity;
      frame.windOpacity = 1;
      return frame;
    }

    const a = T.MathUtils.damp(uniforms.activity.value, target, 5, dt);
    uniforms.activity.value = a;
    uniforms.distanceToEarth.value = distance;
    uniforms.pixelScale.value = dpr * (.8 + .2 * v.zoom);
    uniforms.flowTime.value += dt * (.64 + .84 * a);
    particles.geometry.setDrawRange(0, Math.floor((100 + 800 * a) * (v.low ? .4 : 1)));
    streams.geometry.setDrawRange(0, 56 * 6 * (5 + Math.floor((v.low ? 7 : 20) * a)));
    for (const { mesh, age } of flares) {
      age.value = Math.min(1, age.value + dt / 4);
      mesh.visible = age.value < 1;
    }
    cmeAge.value = Math.min(1, cmeAge.value + dt / 8);
    const f = cmeAge.value;
    const radius = .12 + (1.35 + .9 * a) * Math.pow(f, .76);
    const x = .92 + f * (distance - 2.62);
    for (const { mesh, scale } of shells) {
      mesh.visible = f < 1 && (!v.low || scale > .8);
      mesh.position.set(x, .12 * Math.sin(3 * f), -.32 * f);
      mesh.scale.set(radius * scale * .84, radius * scale, radius * scale);
    }
    // Reduce visual competition from the legacy wind as the streams brighten.
    frame.windOpacity = 1 - .72 * Math.min(1, a * 2);
    frame.activity = a;
    frame.front = (distance - x - radius * .84) * star.scale.x;
    frame.envelope = T.MathUtils.smoothstep(f, 0, .12) * (1 - T.MathUtils.smoothstep(f, .61, 1));
    return frame;
  };
}
