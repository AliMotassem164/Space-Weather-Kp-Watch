"""Browser regression, with optional screenshots via SAVE_SOLAR=1."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

url = os.getenv("WATCH_URL", "http://127.0.0.1:8765")
folder = Path(__file__).resolve().parents[1] / "screenshots" / "solar"
# Read actual shader inputs and draw calls. Step the scene clock for deterministic
# observations of short events without changing simulation data or shader code.
probe = """
const gl=WebGL2RenderingContext.prototype, programs=new WeakMap(), locations=new WeakMap();
const raf=requestAnimationFrame, seen=new WeakSet();
window.audit={time:0, steps:0, frames:0, contexts:0};
window.requestAnimationFrame=f=>raf(()=>f(audit.time));
for(const method of ['clear','getUniformLocation','uniform1f','uniformMatrix4fv',
                     'drawArrays','drawElements','drawElementsInstanced']){
  const orig=gl[method];
  gl[method]=function(...args){
    const result=orig.apply(this,args);
    if(method==='clear'){
      if(!seen.has(this)){seen.add(this);audit.contexts++}
      audit.frames++;
      audit.draws={bubbles:[],arcs:[]};
      if(audit.steps>0){audit.time+=100;audit.steps--}
    }
    if(method==='getUniformLocation'&&result){
      if(!programs.has(args[0]))programs.set(args[0],{});
      locations.set(result,[programs.get(args[0]),args[1]]);
    }
    if(method.startsWith('uniform')&&locations.has(args[0])){
      const [state,key]=locations.get(args[0]);
      if(method==='uniform1f')state[key]=args[1];
      if(key==='modelViewMatrix')state.matrix=Array.from(args[2]);
    }
    if(method.startsWith('draw')){
      const s=programs.get(this.getParameter(this.CURRENT_PROGRAM))||{};
      const d=audit.draws;
      if('cmeAge' in s)d.bubbles.push({...s});
      if('flareAge' in s)d.arcs.push({...s});
      if('lag' in s)d.aurora=args[4];
      if('flowTime' in s){
        if(args[0]===this.POINTS)d.points={...s,count:args[2]};
        else d.wind={...s,count:args[1]};
      }
    }
    return result;
  }
}
"""

with sync_playwright() as pw:
    browser = pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
    p = browser.new_page()
    p.set_default_timeout(45000)
    errors, requests = [], []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    p.on("request", lambda r: requests.append((r.method, r.url)) if "/api/" in r.url else None)
    p.add_init_script(probe)
    p.goto(url, wait_until="networkidle")
    ev, wait, label = p.evaluate, p.wait_for_function, p.get_by_label

    def click(text):
        p.get_by_text(text, exact=True).click()

    def advance(n=1):
        ev("n=>audit.steps=n", n)
        wait("audit.steps===0", polling=50)
        wait("f=>audit.frames>f", arg=ev("audit.frames"), polling=50)
        assert not errors, errors
        return ev("audit.draws")

    def capture(name):
        if os.getenv("SAVE_SOLAR"):
            folder.mkdir(parents=True, exist_ok=True)
            p.mouse.move(1, 1)
            p.wait_for_timeout(350)
            p.screenshot(path=folder / (name + ".png"))

    wait("audit.frames>3")
    for w,h in [(1920,1080),(1360,800),(1280,720),(768,1024),(390,844)]:
        p.set_viewport_size(dict(width=w, height=h))
        for button in ("Trigger CME", "Trigger Solar Flare"):
            p.get_by_text(button, exact=True).click(trial=True)
        assert ev("""() => {
          const box=s=>document.querySelector(s).getBoundingClientRect();
          return document.documentElement.scrollWidth<=innerWidth &&
            box('.controls').bottom<=box('footer').top+1 &&
            box('canvas').width>0 && box('.solar button').width>80 &&
            document.querySelector('.solar').scrollWidth<=box('.solar').width+1
        }"""), (w,h)
    print("PASS five viewport sizes and trigger access")
    p.set_viewport_size(dict(width=1600,height=950))
    ev("window.scrollTo(0,0)")
    p.get_by_title("Magnetic field").click()
    counts = []
    for kp in (2,5,9):
        label("Kp slider").fill(str(kp))
        d = advance(12)
        counts.append(d["points"]["count"])
        assert d["aurora"] == 10 and not d["bubbles"] and not d["arcs"]
        assert d["wind"]["distanceToEarth"] > 3
        assert d["wind"]["flowTime"] == d["points"]["flowTime"]
        print("Kp",kp,"particles",counts[-1],"stream ribbons",d["wind"]["count"]//336)
        if kp == 5:
            capture("wind")
    assert counts[0] < counts[1] < counts[2] <= 900
    assert advance(2)["wind"]["flowTime"] > d["wind"]["flowTime"]
    click("Trigger Solar Flare")
    first = advance(3)["arcs"][0]
    later = advance(12)["arcs"][0]
    assert 0 < first["flareAge"] < later["flareAge"] < .5
    capture("flare")
    click("Trigger Solar Flare")
    arcs = advance(6)["arcs"]
    assert len(arcs)==2 and arcs[0]["matrix"]!=arcs[1]["matrix"]
    assert not advance(36)["arcs"]
    print("PASS flow clock, particle limits, two flare locations and expiry")
    click("Trigger CME")
    early = advance(10)["bubbles"]
    assert len(early)==3
    advance(17)
    click("Trigger Solar Flare")
    mid = advance(15)["bubbles"]
    assert mid[0]["matrix"][12]>early[0]["matrix"][12]
    assert mid[0]["matrix"][0]>early[0]["matrix"][0]
    capture("cme")
    late = advance(30)["bubbles"]
    assert .8 < late[0]["cmeAge"] < 1
    assert not advance(12)["bubbles"]
    click("Trigger CME")
    assert advance(4)["bubbles"]
    label("Reset",exact=True).click()
    assert not advance()["bubbles"]
    print("PASS expanding three-layer CME, outward motion, expiry and reset")
    click("Trigger CME")
    click("Trigger Solar Flare")
    advance(4)
    p.locator(".primary").click()
    click("Pause")
    p.wait_for_timeout(500)
    frozen = ev("audit.frames")
    p.wait_for_timeout(600)
    assert ev("audit.frames")==frozen and ev("audit.draws.bubbles.length")==3
    click("Resume")
    assert advance(3)["bubbles"]
    label("Reset",exact=True).click()
    label("Settings").click()
    click("Lower GPU load")
    label("Close").click()
    click("Trigger CME")
    ev("audit.time+=100")
    wait("audit.draws.aurora===6")
    ev("audit.time+=100")
    wait("audit.draws.bubbles.length===2")
    assert ev("audit.draws.points.count") <= 360
    label("Settings").click()
    click("Lower GPU load")
    label("Visual experience").select_option("original")
    label("Close").click()
    d = advance()
    assert 'points' not in d and 'aurora' not in d and not d['bubbles']
    assert not p.locator(".solar").count()
    label("Settings").click()
    label("Visual experience").select_option("enhanced")
    label("Close").click()
    label("Solar Activity Intensity").fill("35")
    assert advance(12)["points"]["count"] < counts[1]
    label("Enable Solar Activity").click()
    d = advance()
    assert 'points' not in d and d["aurora"]==10 and 'wind' not in d
    p.reload(wait_until="networkidle")
    assert not label("Enable Solar Activity").is_checked()
    assert label("Solar Activity Intensity").input_value()=="35"
    label("Enable Solar Activity").click()
    print("PASS pause, resume, low GPU, Original, independent toggle and preferences")
    click("Trigger CME")
    assert advance(3)["bubbles"] and not requests
    click("Live")
    wait("!audit.draws.points && !audit.draws.bubbles.length")
    wait("!document.querySelector('.track').innerText.toLowerCase().includes('connecting')")
    assert not p.locator(".solar").count()
    assert len(requests)>=4 and all(m=="GET" and "/api/watch/" in u for m,u in requests)
    print("Live observer",p.locator(".track small").all_inner_texts())
    click("Simulation")
    d=advance()
    assert d["points"] and not d["bubbles"] and ev("audit.contexts")==1
    assert not errors, errors
    print("PASS simulation isolation, Live GETs, one context, no console errors")
    browser.close()
