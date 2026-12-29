"""Measure real WebGL draws, including headless Chromium software rasterization."""
import os
import time
import psutil
from playwright.sync_api import sync_playwright

url = os.getenv("WATCH_URL","http://127.0.0.1:8765")
def usage():
    cpu = rss = 0
    for child in psutil.Process().children(recursive=True):
        try:
            times = child.cpu_times()
            cpu += times.user + times.system
            rss += child.memory_info().rss
        except psutil.Error:
            continue
    return cpu, round(rss/2**20)

def sample(p,label):
    before, memory = usage()
    start = time.perf_counter()
    frames = p.evaluate("draws")
    p.wait_for_timeout(4000)
    frames = p.evaluate("draws") - frames
    duration = time.perf_counter() - start
    cpu,rss = usage()
    print(label, "fps", round(frames/duration,2), "CPU cores", round((cpu-before)/duration,2),
          "RSS MiB", memory, rss, flush=True)
    return frames

with sync_playwright() as pw:
    browser = pw.chromium.launch(args=['--enable-unsafe-swiftshader'])
    page = browser.new_page(viewport={"width":1360,"height":800})
    page.add_init_script("""window.draws=0;
    const gl=WebGL2RenderingContext.prototype, clear=gl.clear;
    gl.clear=function(...args){window.draws++;return clear.apply(this,args)}""")
    page.goto(url,wait_until='networkidle')
    page.wait_for_timeout(1500)
    assert sample(page,"normal")>0
    page.get_by_label("Settings").click()
    page.get_by_text("Lower GPU load").click()
    page.get_by_label("Close").click()
    assert sample(page,"economy")>0
    page.locator(".primary").click()
    page.get_by_text("Pause",exact=True).click()
    page.wait_for_timeout(800)
    frozen=sample(page,"paused")
    if not os.getenv("BASELINE"):
        assert frozen==0
    browser.close()
