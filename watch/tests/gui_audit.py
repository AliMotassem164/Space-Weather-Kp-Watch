"""Production-build checks with real WebGL commands and separate, read-only Live polling."""
import os
from playwright.sync_api import sync_playwright

# Observe WebGL uploads and timer lifetimes independently of React state.
instrument = """
window.audit={frames:0,lines:0,wind:0,intervals:new Set(),timeouts:new Set(),contexts:0};
const g=WebGL2RenderingContext.prototype, names=new WeakMap(), seen=new WeakSet();
for(const method of ['clear','drawArrays','getUniformLocation','uniform1f','uniformMatrix4fv']){
 const orig=g[method];
 g[method]=function(...a){
  const result=orig.apply(this,a);
  if(method==='clear'){audit.frames++;if(!seen.has(this)){audit.contexts++;seen.add(this)}}
  if(method==='getUniformLocation'&&result)names.set(result,a[1]);
  if(method==='uniform1f'&&['power','k','time','t'].includes(names.get(a[0])))audit[names.get(a[0])]=a[1];
  if(method==='uniformMatrix4fv'&&names.get(a[0])==='modelViewMatrix'){
    const m=a[2];
    if(m[12]>0 && Math.abs(m[13])<0.001 && Math.hypot(m[0],m[1],m[2])>0.5){
     if(!audit.scales)audit.scales={};
     audit.scales[Math.round(Math.hypot(m[0],m[1],m[2])*1000)]=audit.frames;
    }
  }
  if(method==='drawArrays'&&a[0]===this.LINE_STRIP)audit.lines++;
  if(method==='drawArrays'&&a[0]===this.LINES)audit.wind=a[2]/2;
  return result
 }
}
const si=setInterval,ci=clearInterval,st=setTimeout,ct=clearTimeout;
window.setInterval=(fn,d,...a)=>{let id=si(fn,d,...a);if(d===15000)audit.intervals.add(id);return id}
window.clearInterval=id=>{audit.intervals.delete(id);ci(id)}
window.setTimeout=(fn,d,...a)=>{
 let id=st(()=>{audit.timeouts.delete(id);fn(...a)},d);
 if([.5,1,2,4,8].some(x=>[385,740].includes(d*x)))audit.timeouts.add(id);
 return id
}
window.clearTimeout=id=>{audit.timeouts.delete(id);ct(id)}
"""

with sync_playwright() as pw:
    browser=pw.chromium.launch(args=['--enable-unsafe-swiftshader'])
    page=browser.new_page(viewport={'width':1360,'height':800})
    page.set_default_timeout(20000)
    page.add_init_script(instrument)
    errors=[]
    api=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.on('console',lambda m:errors.append(m.text) if m.type=='error' else None)
    page.on('request',lambda r:api.append((r.method,r.url)) if '/api/' in r.url else None)
    page.goto(os.getenv('WATCH_URL','http://127.0.0.1:8765'),wait_until='networkidle')
    ev=page.evaluate
    wait=page.wait_for_function
    loc=page.locator
    label=page.get_by_label
    title=page.get_by_title
    text=page.get_by_text
    primary=loc('.primary')
    slider=label('Kp slider')
    scenario=loc('select').first
    tag=loc('.tag')
    def result():
        loc('.track button').last.click()
        loc('.counts').wait_for()
        return ev("Object.fromEntries([...document.querySelectorAll('.counts div')].map(d=>[d.firstChild.innerText,+d.lastChild.innerText]))")
    def close():
        label('Close').click()
    def complete():
        wait("document.querySelector('.tag').innerText.toLowerCase().includes('complete')",timeout=45000)
    def canvas():
        page.mouse.move(2,2)
        page.wait_for_timeout(320)
        return loc('canvas').screenshot(animations='disabled')
    wait("audit.frames>3&&audit.wind>0")
    for width,height in [(360,740),(390,844),(768,1024),(912,700),(1280,720),(1360,800)]:
        page.set_viewport_size(dict(width=width,height=height))
        assert ev("""() => {
          const box=s=>document.querySelector(s).getBoundingClientRect()
          return document.documentElement.scrollWidth<=innerWidth&&box('.controls').bottom<=box('footer').top+1
             &&box('canvas').width>0&&box('canvas').height>0&&box('footer').right<=innerWidth
          }"""),width
    print('PASS responsive layout at six sizes')
    for i in range(10):
        slider.fill(str(i))
        assert label('Kp Index').input_value()==str(i)
        band=['Quiet']*4+['Minor Storm']*2+['Moderate to Strong Storm']*2+['Severe Storm']*2
        assert band[i] in loc('.level').inner_text()
        wait(f"Math.abs(audit.power-{i}/9)<.001 && Math.abs(audit.k-{i}/9)<.001 && audit.wind===Math.floor(1900*(.35+.65*({i}/9)))")
    assert ev('audit.lines>0')
    print('PASS all bands, wind draw counts and solar/aurora uniforms')
    label('Kp Index').fill('2')
    assert slider.input_value()=='2'
    for name,kp in [('Quiet conditions',2),('Active conditions',5),('Strong storm',7),('Severe storm',9),('Invalid observation',5),('Duplicate observation',5),('Late arrival',5),('Custom',5)]:
        scenario.select_option(name)
        assert slider.input_value()==str(kp)
    print('PASS number input and every scenario')
    label('Readings').select_option('10')
    label('Interval').select_option('60')
    label('Speed').select_option('0.5')
    primary.click()
    assert scenario.is_disabled() and slider.is_disabled() and label('Readings').is_disabled() and label('Interval').is_disabled()
    primary.click()
    wait("audit.timeouts.size===0")
    page.wait_for_timeout(450)
    frozen=ev('audit.frames')
    # Reset view returns to the prime orientation, not the angle reached at pause.
    before=canvas()
    page.wait_for_timeout(350)
    assert ev('audit.frames')==frozen
    rect=loc('canvas').bounding_box()
    x,y=rect['x']+.64*rect['width'],rect['y']+rect['height']/2
    page.mouse.move(x,y)
    page.mouse.down()
    page.mouse.move(x+100,y+25,steps=6)
    page.mouse.up()
    assert canvas()!=before
    dragged=canvas()
    title("Reset view").click()
    before=canvas()
    assert before!=dragged
    title('Zoom in').click()
    assert canvas()!=before
    title('Zoom out').click()
    assert loc('.caption').count()==2
    assert canvas()==before
    title('Magnetic field').click()
    assert canvas()!=before
    assert title('Magnetic field').get_attribute('aria-pressed')=='false'
    print('PASS frozen rendering, drag, zoom, camera reset, field layer')
    label('Speed').select_option('8')
    primary.click()
    wait('audit.timeouts.size===1')
    complete()
    assert ev('audit.timeouts.size===0')
    counts=result()
    assert counts['Generated']==counts['Validated']==counts['Active']==counts['Kafka published']==counts['Spark processed']==counts['Aggregated readings']==10
    assert counts['Window groups']==2 and counts['Completed windows']==0
    loc('.bucket').first.wait_for()
    assert '5.132' in loc('aside').inner_text() and '5.198' in loc('aside').inner_text()
    close()
    print('PASS pause, resume, speed, ten readings, means and window counts')
    for name,key,value in [('Quiet conditions','Quiet',1),('Invalid observation','Rejected',1),('Duplicate observation','Duplicates',1),('Late arrival','Too late',1),('Strong storm','Active',1),('Severe storm','Active',1)]:
        scenario.select_option(name)
        if name!='Duplicate observation':label('Readings').select_option('1')
        primary.click()
        complete()
        counts=result()
        assert counts[key]==value and counts['Generated']==(2 if key in ('Duplicates','Too late') else 1),counts
        if key in ('Rejected','Quiet'):assert counts['Kafka published']==0
        close()
    print('PASS repeated runs, quiet, invalid, duplicate, late, strong, severe')
    text('Execution logs').click()
    assert 'Kp 9' in loc('aside').inner_text()
    close()
    label('Interval').select_option('300')
    label('Readings').select_option('5')
    primary.click()
    complete()
    assert result()['Completed windows']==2
    close()
    primary.click()
    label('Reset',exact=True).click()
    page.wait_for_timeout(950)
    assert ev('audit.timeouts.size===0') and not any(result().values())
    close()
    assert slider.input_value()=='5' and label('Speed').input_value()=='1' and label('Interval').input_value()=='60'
    assert title('Magnetic field').get_attribute('aria-pressed')=='true'
    assert not errors and not api,(errors,api)
    print('PASS interval, watermark closure, logs, reset during run, zero simulation API calls')
    page.locator('.generate').click()
    primary.click()
    phase=loc('.progress').inner_text()
    for i in range(3):
        text('Live',exact=True).click()
        wait("audit.intervals.size===1&&audit.timeouts.size===0")
        if i==0:
            text('Connected',exact=True).wait_for()
            text('Inspect response').click()
            text('Last retained success',exact=False).wait_for()
            close()
        text('Simulation',exact=True).click()
        wait("audit.intervals.size===0")
        assert phase==loc('.progress').inner_text()
        assert primary.inner_text()=='Resume'
    assert ev('audit.contexts===1 && audit.timeouts.size===0')
    assert all(m=='GET' and '/api/watch/' in url for m,url in api)
    assert not errors,errors
    print('PASS three Live round trips, one WebGL context, no residual timers or browser errors')
    browser.close()
