import test from "node:test";
import assert from "node:assert/strict";
import * as T from "three";
import { createMagnetosphere } from "../src/magnetosphere.ts";

test("sunward cap and antisolar tail under rotation, zoom and camera orbit", () => {
  const world = new T.Scene(), sun = new T.Group(), globe = new T.Group();
  const earth = new T.Mesh(), camera = new T.OrthographicCamera(-6,6,4,-4,.1,100);
  globe.add(earth);
  world.add(sun, globe);
  const magnet = createMagnetosphere(world, sun, globe, earth);
  const root = world.children.at(-1)!;
  const solar = { activity: .7, front: Infinity, envelope: 0, windOpacity: 1 };
  const state = { enhanced: true, live: false, fields: true, kp: 5, low: false,
    solar: { reset: 0 }, magnet: { enabled: true, boundary: true, tail: true, shock: true } };
  globe.position.set(1, .3, -1);
  for (let i=0; i<16; i++) {
    const angle = i * Math.PI / 8;
    globe.scale.setScalar(.6 + i*.066);
    sun.scale.setScalar(.548 * globe.scale.x);
    sun.position.set(5*Math.cos(angle), Math.sin(2*angle), 5*Math.sin(angle));
    globe.rotation.set(.2*i,0,-.22);
    earth.rotation.y = .6*i;
    camera.position.set(17*Math.sin(angle), 3, 17*Math.cos(angle));
    camera.lookAt(globe.position);
    camera.zoom = .6 + .05*i;
    camera.updateProjectionMatrix();
    camera.updateMatrixWorld();
    magnet.update(state as Parameters<typeof magnet.update>[0], .05, solar);
    world.updateMatrixWorld();
    const away = globe.position.clone().sub(sun.position).normalize();
    const actual = new T.Vector3(1,0,0).transformDirection(root.matrixWorld);
    assert.ok(actual.dot(away) > .999999);
    const u = (root.children[0] as T.Mesh<T.BufferGeometry,T.ShaderMaterial>).material.uniforms;
    const tail = root.localToWorld(new T.Vector3(u.reach.value,0,0));
    const nose = root.localToWorld(new T.Vector3(-u.nose.value,0,0));
    assert.ok(nose.distanceTo(globe.position)>globe.scale.x);
    assert.ok(tail.distanceTo(sun.position)>globe.position.distanceTo(sun.position));
    const center = globe.position.clone().project(camera);
    const solarDirection = sun.position.clone().project(camera).sub(center);
    assert.ok(nose.project(camera).sub(center).dot(solarDirection)>0);
    assert.ok(tail.project(camera).sub(center).dot(solarDirection)<0);
  }
  magnet.dispose();
});
