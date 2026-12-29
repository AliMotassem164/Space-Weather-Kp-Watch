"""Capture actual live NiFi UI with the logged-in identity hidden."""
import flow as f
from api import session
from playwright.sync_api import sync_playwright
g=f.open_group()
with sync_playwright() as pw:
    browser=pw.chromium.launch()
    page=browser.new_page(ignore_https_errors=True,viewport=dict(width=7400,height=1920))
    host='https://localhost:8443'
    page.context.add_cookies([dict(name='__Secure-Authorization-Bearer',value=session.headers['Authorization'][7:],url=host,httpOnly=True,secure=True)])
    page.goto(host+'/nifi/?processGroupId='+g+'&componentIds='+f.ids['07'])
    page.wait_for_timeout(4000)
    print(page.url.split('?')[0],page.locator('g.processor').count())
    page.add_style_tag(content='#current-user-container { visibility:hidden !important; }')
    page.mouse.click(4900,1550)
    page.wait_for_timeout(1500)
    assert page.locator('g.processor').count()==18
    page.screenshot(path='nifi/screenshots/canvas.png')
    page.set_viewport_size(dict(width=2340,height=1240))
    for name,n in [('ingestion','01'),('running','07'),('publishing','10')]:
        page.goto(host+'/nifi/?processGroupId='+g+'&componentIds='+f.ids[n])
        page.reload()
        page.wait_for_selector('g.processor')
        page.add_style_tag(content='#current-user-container {visibility:hidden!important}')
        page.wait_for_timeout(2200)
        page.screenshot(path='nifi/screenshots/'+name+'.png')
    page.mouse.click(1500,1000)
    page.locator('button[ng-click*="openConfigureOrDetailsView"]').first.click(timeout=4000)
    page.get_by_text('Controller Services',exact=True).filter(visible=True).first.click(timeout=6000)
    page.wait_for_timeout(1300)
    page.screenshot(path='nifi/screenshots/services.png')
    browser.close()
