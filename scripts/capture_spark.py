"""Display saved stdout table excerpts verbatim in a browser and capture them."""
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch()
    for log in map(Path, sys.argv[1:]):
        data = log.read_bytes()
        text = data.decode('utf-16' if data.startswith(b'\xff\xfe') else 'utf-8-sig')
        lines = text.splitlines()
        excerpt = [line for line in lines if line.startswith(('Spark 4.', 'Parsed Kafka', '|', '+-', 'Batch:', 'Window updates', 'Rejected records', 'Committed query'))]
        if not any(line.startswith('|') for line in excerpt):
            raise ValueError('No console tables in '+str(log))
        dest = Path('results/screenshots') / (log.parent.name+'-spark' if log.stem=='spark' else log.stem)
        dest.with_suffix('.txt').write_text('\n'.join(excerpt)+'\n',encoding='utf8')
        page = browser.new_page(viewport={'width':max(1280, max(map(len,excerpt))*11+100),'height':400})
        page.goto(dest.with_suffix('.txt').resolve().as_uri())
        page.add_style_tag(content='body{background:#101b2a;color:#e6f5ff;margin:30px}pre{font:17px/1.52 Consolas,monospace;white-space:pre}')
        page.screenshot(path=str(dest.with_suffix('.png')),full_page=True)
        page.close()
    browser.close()
