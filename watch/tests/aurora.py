"""Render checks for the production browser build. Requires Playwright and Pillow."""
from io import BytesIO
import os
from pathlib import Path
from PIL import Image, ImageChops
from playwright.sync_api import sync_playwright

URL = os.getenv("WATCH_URL", "http://127.0.0.1:8765")
screens = Path(__file__).resolve().parents[1] / "screenshots" / "aurora"

# Compare frames at one fixed animation time with and without the curtain draw.
# Capture deliverables before suppressing any drawing. No shader edits or mock Kp.
probe = """
const g=WebGL2RenderingContext.prototype;
const raf=requestAnimationFrame, names=new WeakMap(), mats=new WeakMap();
window.trace={freeze:false,hide:false,count:0,samples:[],time:0};
window.requestAnimationFrame=f=>raf(t=>{
  if(!trace.freeze)trace.time=t;
  f(trace.time);
});
const lookup=g.getUniformLocation, uf=g.uniform1f, matrix=g.uniformMatrix4fv;
g.getUniformLocation=function(prog,name){
 const loc=lookup.apply(this,arguments);
 if(loc){
   names.set(loc,[name,prog]);
   if(name==='day') trace.planet=prog;
   if(name==='lag') trace.curtains=prog;
 }
 return loc;
}
g.uniform1f=function(location,value){
 const entry=names.get(location);
 if(entry && entry[1]===trace.curtains)trace[entry[0]]=value;
 return uf.apply(this,arguments);
}
g.uniformMatrix4fv=function(location,transpose,value){
 const entry=names.get(location);
 if(entry && entry[0]==='modelViewMatrix')mats.set(entry[1],Array.from(value));
 return matrix.apply(this,arguments);
}
const draw=g.drawElementsInstanced;
g.drawElementsInstanced=function(mode,n,type,offset,instances){
 trace.count++;
 trace.instances=instances;
 trace.earth=mats.get(trace.planet);
 trace.oval=mats.get(trace.curtains);
 trace.samples.push([trace.k,trace.k+trace.lag,trace.phase]);
 if(!trace.hide)return draw.apply(this,arguments);
}
"""


def channel_change(a,b):
    diff=ImageChops.difference(a,b)
    return sum(sum(i*n for i,n in enumerate(ch.histogram())) for ch in diff.split())


with sync_playwright() as pw:
    browser=pw.chromium.launch(args=['--enable-unsafe-swiftshader'])
    p=browser.new_page(viewport={'width':1680,'height':1050})
    p.set_default_timeout(60000)
    errors=[]
    p.on("pageerror",lambda e:errors.append(str(e)))
    p.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
    p.add_init_script(probe)
    p.goto(URL,wait_until="networkidle")
    p.wait_for_function("trace.count>3")
    assert p.evaluate('trace.instances')==10
    start=p.evaluate('trace.oval')
    p.wait_for_timeout(600)
    oval,earth=p.evaluate("[trace.oval,trace.earth]")
    assert start and start!=oval==earth
    print("PASS Earth and polar mesh have identical rotating model-view matrices")
    p.get_by_title("Magnetic field").click()
    for _ in range(2):
        p.get_by_title("Zoom in").click()
    p.mouse.move(4,4)
    p.wait_for_timeout(350)
    totals=[]
    for kp in [0,2,4,5,7,9]:
        p.evaluate("trace.samples=[]")
        p.get_by_label("Kp slider").fill(str(kp))
        p.wait_for_function("target=>Math.abs(trace.k-target)<1e-5 && Math.abs(trace.lag)<.0005",arg=kp/9)
        p.evaluate("trace.freeze=true")
        p.wait_for_timeout(220)
        samples=p.evaluate("trace.samples")
        transition=[s for s in samples if abs(s[0]-kp/9)<1e-5]
        assert len(transition)>=6 and abs(transition[0][1]-kp/9)>.005
        for a,b in zip(transition,transition[1:]):
            assert abs(b[1]-kp/9)<=abs(a[1]-kp/9)+.000001
            assert 0<=b[2]-a[2]<.2
        image=p.screenshot()
        if kp in [2,5,9] and os.getenv('SAVE_AURORA'):
            screens.mkdir(parents=True,exist_ok=True)
            (screens/f'kp-{kp}.png').write_bytes(image)
        p.evaluate("trace.hide=true")
        p.wait_for_timeout(350)
        ref=p.screenshot()
        p.evaluate("trace.hide=false; trace.freeze=false")
        a=Image.open(BytesIO(image)).convert("RGB")
        b=Image.open(BytesIO(ref)).convert("RGB")
        box=p.locator("canvas").bounding_box()
        mid=int(box['y']+box['height']/2)
        north=(0,0,a.width,mid-55)
        south=(0,mid+55,a.width,a.height)
        equator=(0,mid-55,a.width,mid+55)
        energies=[channel_change(a.crop(area),b.crop(area)) for area in [north,south,equator]]
        print('Kp',kp,'RGB change north / south / equator',energies,flush=True)
        assert min(energies[:2])>0 and energies[2]==0
        totals.append(sum(energies))
    assert totals[0]<totals[1]<totals[2]<totals[3]<totals[4]<totals[5]
    print('PASS six smooth Kp transitions and both hemispheres without equatorial spill')
    p.get_by_label("Settings").click()
    p.get_by_text("Lower GPU load").click()
    p.wait_for_function("trace.instances===6")
    p.get_by_label("Visual experience").select_option("original")
    p.wait_for_timeout(400)
    draws=p.evaluate("trace.count")
    p.wait_for_timeout(400)
    assert p.evaluate("trace.count")==draws
    p.reload(wait_until="networkidle")
    assert p.evaluate("trace.count")==0
    p.get_by_label("Settings").click()
    assert p.get_by_label("Visual experience").input_value()=="original"
    p.get_by_label("Visual experience").select_option("enhanced")
    p.wait_for_function("trace.count>1 && trace.instances===10")
    assert not errors,errors
    print("PASS low GPU, Original persistence, Enhanced restore and no browser errors")
    browser.close()
