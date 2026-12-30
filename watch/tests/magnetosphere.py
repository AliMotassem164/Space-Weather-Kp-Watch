"""Inspect rendered Three.js frames. Set SAVE_MAGNET=1 to save evidence."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

url = os.getenv("WATCH_URL", "http://127.0.0.1:8765")
folder = Path(__file__).resolve().parents[1] / "screenshots" / "magnetosphere"

# Attribute shader uploads to the program actually used for each draw call.
probe = """
const gl=WebGL2RenderingContext.prototype, programs=new WeakMap(), locations=new WeakMap();
const contexts=new WeakSet(), active=new WeakMap();
const use=gl.useProgram;
gl.useProgram=function(program){
 active.set(this,program);
 return use.apply(this,arguments);
};
window.audit={frames:0, contexts:0, created:0, deleted:0};
for(const name of ['getUniformLocation','uniform1f','uniform3f','uniformMatrix4fv','clear','drawArrays','drawElements','drawElementsInstanced','createBuffer','deleteBuffer']){
 const original=gl[name];
 gl[name]=function(...a){
  const result=original.apply(this,a);
  if(name==='createBuffer')audit.created++;
  if(name==='deleteBuffer')audit.deleted++;
  if(name==='clear'){
   audit.frames++;
   if(!contexts.has(this)){contexts.add(this);audit.contexts++}
   audit.draws={layers:[],lines:[]};
  }
  if(name==='getUniformLocation' && result){
   if(!programs.has(a[0]))programs.set(a[0],{});
   const s=programs.get(a[0]);
   if(['day','sun'].includes(a[1]))s[a[1]]=true;
   locations.set(result,[s,a[1]]);
  }
  if(name.startsWith('uniform')&&locations.has(a[0])){
   const [s,key]=locations.get(a[0]);
   if(name==='uniform1f')s[key]=a[1];
   if(name==='uniform3f'&&key==='pole')s.pole=a.slice(1);
   if(key==='modelViewMatrix')s.m=Array.from(a[2]);
  }
  if(name.startsWith('draw')){
   const s=programs.get(active.get(this))||{}, d=audit.draws;
   if(s.day)d.globe=s.m;
   if(s.sun)d.sun=s.m;
   if('layer' in s && 'nose' in s)d.layers.push({...s,count:a[1]});
   if('night' in s && 'pole' in s)d.lines.push({...s,count:a[2]});
   if('lag' in s)d.aurora=a[4];
   if('cmeAge' in s)d.cme=s.cmeAge;
   if('flareAge' in s)d.flare=s.flareAge;
   if('flowTime' in s)d.flow=s.flowTime;
  }
  return result;
 };
}
const raf=requestAnimationFrame;
audit.time=0; audit.ticks=0;
window.requestAnimationFrame=f=>raf(()=>{
  if(audit.ticks>0 && audit.last!==audit.frames){
    audit.last=audit.frames;
    audit.time+=100;
    audit.ticks--;
  }
  f(audit.time);
});
"""

with sync_playwright() as pw:
    browser = pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
    p = browser.new_page(viewport={"width": 1880, "height": 1060})
    p.set_default_timeout(60000)
    p.add_init_script(probe)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    p.goto(url, wait_until="networkidle")
    ev, wait, label = p.evaluate, p.wait_for_function, p.get_by_label
    switch = label("Enable Magnetosphere")
    slider = label("Kp slider")

    def step(n=1):
        ev("n=>audit.ticks=n", n)
        wait("audit.ticks===0", polling=60)
        wait("audit.frames>audit.last", polling=60)
        assert not errors, errors
        return ev("audit.draws")

    def shot(name):
        if os.getenv("SAVE_MAGNET"):
            folder.mkdir(parents=True, exist_ok=True)
            ev("document.activeElement.blur()")
            p.mouse.move(2, 2)
            p.wait_for_timeout(260)
            p.screenshot(path=folder / (name + ".png"))

    def layers(frame):
        return sorted(s["layer"] for s in frame["layers"])

    wait("audit.frames>3")
    previous = None
    for kp in (0,2,4,5,7,9):
        slider.fill(str(kp))
        first = step()["layers"][0]
        d = step(13)
        cap = d["layers"][0]
        assert layers(d)==[0,1,2] and len(d["lines"])==2
        assert d["aurora"]==10 and "flow" in d and "cme" not in d
        assert d["sun"][12]<cap["m"][12]==d["globe"][12] and cap["m"][0]>0
        assert cap["nose"]>1 and cap["shockGap"]>0 and cap["impact"]==0
        assert cap["clock"]>first["clock"]
        if previous:
            assert cap["nose"] < first["nose"] < previous["nose"]
            assert cap["reach"] > first["reach"] > previous["reach"]
        print("Kp", kp, "nose / shock / tail", *(round(x,3) for x in (
            cap["nose"],cap["nose"]+cap["shockGap"],cap["reach"])))
        previous = cap
        if kp in (2,5,9):
            shot(f"kp-{kp}")

    old = d["lines"][0]["pole"]
    assert step(4)["lines"][0]["pole"] != old
    box = p.locator("canvas").bounding_box()
    x,y = box["x"]+.64*box["width"],box["y"]+box["height"]*.5
    p.mouse.move(x,y)
    p.mouse.down()
    p.mouse.move(x+105,y+46,steps=4)
    p.mouse.up()
    after = step()
    assert after["layers"][0]["m"] == cap["m"]
    assert abs(after["lines"][0]["pole"][2]-old[2])>.1
    p.get_by_title("Reset view").click()
    for _ in range(3):
        p.get_by_title("Zoom out").click()
    far = step()
    assert far["layers"][0]["m"][0] < cap["m"][0]
    shot("tail")
    p.get_by_title("Reset view").click()
    p.get_by_title("Zoom in").click()
    assert step()["layers"][0]["m"][0]>cap["m"][0]
    p.get_by_title("Reset view").click()
    print("PASS six smooth levels, rotation, tilt, fixed solar axis and zoom")

    label("Magnetotail",exact=True).click()
    d = step()
    assert layers(d)==[0,1] and len(d["lines"])==1
    shot("shock-lines")
    label("Bow Shock",exact=True).click()
    assert layers(step())==[0]
    label("Magnetopause",exact=True).click()
    assert not layers(step())
    label("Field Lines",exact=True).click()
    assert not step()["lines"]
    for key in ["Magnetopause","Field Lines","Bow Shock","Magnetotail"]:
        label(key,exact=True).click()
    assert layers(step())==[0,1,2]
    p.get_by_title("Zoom out").click()
    p.get_by_text("Trigger CME",exact=True).click()
    early = step(8)["layers"][0]
    assert early["impact"]==0
    step(27)
    p.get_by_text("Trigger Solar Flare",exact=True).click()
    d = step(14)
    hit = d["layers"][0]
    print("CME age",d["cme"],"impact",hit["impact"],"nose",hit["nose"])
    assert hit["impact"]>.35 and hit["nose"]<early["nose"] and hit["reach"]>=early["reach"]
    assert d["aurora"] and "flare" in d and len(d["lines"])==2
    shot("interaction")
    p.get_by_title("Reset view").click()
    step(4)
    shot("combined")
    recovered = step(37)
    assert recovered["layers"][0]["impact"]<.01 and "cme" not in recovered
    print("PASS layer visibility, simultaneous flare/CME/aurora, contact and recovery")

    switch.click()
    d = step()
    assert not d["lines"] and not layers(d) and d["aurora"] and "flow" in d
    p.reload(wait_until="networkidle")
    assert not switch.is_checked() and not layers(step())
    label("Settings").click()
    label("Magnetosphere in Simulation").click()
    label("Visual experience").select_option("original")
    label("Close").click()
    d = step()
    assert not layers(d) and "flow" not in d and "aurora" not in d
    shot("original")
    p.set_viewport_size({"width": 1100, "height": 760})
    label("Settings").click()
    label("Visual experience").select_option("enhanced")
    p.get_by_text("Lower GPU load").click()
    label("Close").click()
    d = step(3)
    assert d["aurora"]==6 and d["layers"][0]["count"]<cap["count"]
    assert d["lines"][0]["count"] < after["lines"][0]["count"]
    label("Settings").click()
    p.get_by_text("Lower GPU load").click()
    label("Close").click()
    step(2)
    before = ev("audit.created-audit.deleted")
    for _ in range(10):
        ev("""async () => {
          const control=document.querySelector('.magnet input');
          for(let j=0;j<10;j++){
            control.click();
            await new Promise(resolve=>requestAnimationFrame(resolve));
          }
        }""")
    assert layers(step())==[0,1,2] and ev("audit.created-audit.deleted")==before
    assert ev("audit.contexts")==1 and not errors,errors
    print("PASS persisted switch, settings, Original, low GPU, 100 toggles, stable WebGL buffers and no console errors")
    browser.close()
