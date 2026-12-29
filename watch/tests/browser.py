from playwright.sync_api import sync_playwright
import os
with sync_playwright() as pw:
    b=pw.chromium.launch(args=['--enable-unsafe-swiftshader'])
    p=b.new_page(viewport={'width':1360,'height':800})
    errors=[]
    network=[]
    p.on('request',lambda r:network.append(r.url))
    p.on('pageerror',lambda e:errors.append(e.stack))
    p.on('console',lambda m:errors.append(m.text[:1000]) if m.type=='error' else None)
    p.goto(os.environ.get('WATCH_URL','http://127.0.0.1:5174'),wait_until='networkidle')
    p.wait_for_timeout(1500)
    assert p.screenshot().startswith(b'\x89PNG')
    p.set_viewport_size(dict(width=390,height=844))
    assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
    p.set_viewport_size(dict(width=1360,height=800))
    p.get_by_text('Generate observation').click(timeout=15000)
    p.get_by_text('Pause',exact=True).click()
    p.get_by_text('Resume',exact=True).click()
    p.get_by_text('Window updated',exact=False).wait_for(timeout=30000)
    p.get_by_text('Results',exact=False).first.click()
    p.get_by_text('Mean 5.000',exact=False).wait_for(timeout=5000)
    assert not any('/api/' in u for u in network)
    assert not errors,errors
    p.get_by_label('Close').click()
    p.get_by_label('Reset',exact=True).click()
    assert '0 published' in p.locator('footer').inner_text()
    print('Simulation browser passed')
    if os.environ.get('TEST_LIVE'):
        p.get_by_text('Live',exact=True).click()
        p.get_by_text('Connected',exact=True).wait_for(timeout=20000)
        p.get_by_text('Apache NiFi',exact=False).first.click()
        p.get_by_text('01 - NOAA',exact=False).wait_for(timeout=10000)
        p.get_by_label('Close').click()
        p.get_by_text('Apache Spark',exact=False).first.click()
        p.get_by_text('Parsed input',exact=False).wait_for(timeout=10000)
        assert not errors,errors
        print('Live browser passed')
    b.close()
