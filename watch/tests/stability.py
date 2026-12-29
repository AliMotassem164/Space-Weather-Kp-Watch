"""Finite Chromium stress test, checking retained heap and real motion."""
import os
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b=pw.chromium.launch(args=['--enable-unsafe-swiftshader'])
    page=b.new_page(viewport=dict(width=1000,height=720))
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.add_init_script("""
    window.motion={};
    const g=WebGL2RenderingContext.prototype, u=g.getUniformLocation, m=g.uniformMatrix4fv, locations=new WeakSet();
    g.getUniformLocation=function(p,k){const l=u.apply(this,arguments);if(l&&k==='modelViewMatrix')locations.add(l);return l};
    g.uniformMatrix4fv=function(l,transpose,v){
      if(locations.has(l)&&Math.abs(v[13])<0.001&&Math.abs(v[12])>0.1){
        const scale=Math.hypot(v[0],v[1],v[2]);
        if(v[12]<0&&scale>0.25&&Math.abs(v[2])>0.001)motion.sun=v[2];
        if(v[12]>0&&scale>0.5&&Math.abs(v[2])>scale*.5)motion.earth=v[2];
      }
      return m.apply(this,arguments);
    }
    """)
    page.goto(os.getenv('WATCH_URL','http://127.0.0.1:8765'),wait_until='networkidle')
    page.wait_for_function("motion.sun && motion.earth")
    before=page.evaluate("({...motion})")
    page.wait_for_timeout(700)
    after=page.evaluate("({...motion})")
    assert before['sun']!=after['sun'] and before['earth']!=after['earth']
    print('PASS moving Sun and Earth model matrices',flush=True)
    session=page.context.new_cdp_session(page)
    samples=[]
    print('Before first locator',session.send('Memory.getDOMCounters'))
    assert page.locator('canvas').count()==1 and '0 received' in page.locator('footer').inner_text()
    print('After first locator',session.send('Memory.getDOMCounters'))
    # Warm lazy browser resources and shader uploads before checking for retained objects.
    page.wait_for_timeout(3000)
    for i in range(10):
        page.evaluate("""async () => {
          for(let j=0;j<10;j++){
            document.querySelector('.primary').click();
            await Promise.resolve();
            if(!document.querySelector('.primary').innerText.includes('Pause'))throw Error('Run did not start');
            document.querySelector('[aria-label=Reset]').click();
            await Promise.resolve();
          }
        }""")
        page.wait_for_timeout(950)
        session.send('HeapProfiler.collectGarbage')
        metrics=session.send('Memory.getDOMCounters')
        heap=session.send('Runtime.getHeapUsage')['usedSize']
        print('After',10*(i+1),'run/reset cycles',round(heap/1048576,2),'MiB JS',metrics,flush=True)
        samples.append((heap,metrics['nodes'],metrics['jsEventListeners']))
        assert page.locator('canvas').count()==1 and '0 received' in page.locator('footer').inner_text()
    assert not errors and all(last-first < margin for (first,last,margin) in zip(samples[0],samples[-1],(2097152,40,10)))
    print('PASS bounded heap, DOM and listeners across 100 cycles')
    b.close()
