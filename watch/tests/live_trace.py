"""Read-only end-to-end browser checks. Does not schedule or start any jobs."""
from playwright.sync_api import sync_playwright
from datetime import datetime, timezone
import os

url = os.getenv("WATCH_URL", "http://127.0.0.1:8765")
running = os.getenv("EXPECT_SPARK") == "1"
with sync_playwright() as pw:
    browser = pw.chromium.launch(args=["--enable-unsafe-swiftshader"])
    page = browser.new_page(viewport={"width": 1360, "height": 800})
    samples = {k: [] for k in ("noaa", "nifi", "kafka", "spark")}
    errors = []
    def observe(response):
        if "/api/watch/" in response.url:
            assert response.request.method == "GET"
            key = response.url.split("/")[-1]
            samples[key].append(response.json())
    page.on("response", observe)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url, wait_until="networkidle")
    page.get_by_text("Live", exact=True).click()
    for key in samples:
        page.wait_for_function("() => document.querySelectorAll('.track small').length===5")
        for _ in range(80):
            if samples[key]:
                break
            page.wait_for_timeout(200)
        assert samples[key] and samples[key][-1]["data"], key
    assert page.locator(".track em").count() == 0
    print("PASS initial samples have no false arrival pulses")
    def open_stage(i):
        page.locator(".track button").nth(i).click()
        page.locator("aside").wait_for()
    def close():
        page.get_by_label("Close").click()
    a=samples["noaa"][-1]["data"]
    row=a["latest"]
    panel=page.locator(".controls").inner_text()
    assert row["time_tag"] in panel and f"Kp {row['kp_index']}" in panel
    assert "old at sampling" in panel and "HTTP 200" in panel
    open_stage(0)
    page.get_by_text("Last retained success", exact=False).wait_for()
    assert a["endpoint"] in page.locator("aside").inner_text()
    import json
    assert json.loads(page.locator("aside pre").inner_text()) == row
    print("PASS NOAA response and values", a["received"],row)
    close()
    open_stage(1)
    page.locator("aside .bucket").first.wait_for()
    cards=page.locator("aside .bucket").all_inner_texts()
    assert len(cards)==18
    for card,p in zip(cards,samples["nifi"][-1]["data"]["processors"]):
        assert p["name"] in card and p["state"] in card and p["validation"] in card
        assert f"{p['incoming']} / {p['outgoing']}" in card
    print("PASS NiFi 18 processors and counts")
    close()
    open_stage(2)
    k=samples["kafka"][-1]["data"]
    item=k["messages"][0]
    top=page.locator("aside pre").first.inner_text()
    assert str(item["offset"]) in top and item["key"] in top
    assert json.loads(top[top.index("{"):])==item["payload"]
    print("PASS Kafka newest retained value",item)
    close()
    # Polling must continue without a reload, including through runner startup.
    deadline = 130 if running else 35
    for _ in range(deadline):
        snap=samples["spark"][-1]
        if len(samples["spark"])>=2 and snap["status"]==("Container up" if running else "Stopped"):
            break
        page.wait_for_timeout(1000)
    assert snap["status"]==("Container up" if running else "Stopped"),snap
    assert all(len(items)>=2 and items[0]['at']!=items[-1]['at'] for items in samples.values())
    print("PASS independent polling",[(key,len(items),items[-1]["status"]) for key,items in samples.items()])
    for i in (3,4):
        open_stage(i)
        page.get_by_text("Window batches",exact=False).wait_for()
        body=page.locator("aside").inner_text()
        w=snap["data"]
        assert w["log"] in body and ("Historical console" in body)==(not running)
        assert "In simulation" not in body
        assert len(w["rows"])==page.locator("aside .bucket").count()
        if not w["rows"]:
            assert "No window updates" in body
        close()
    print("PASS Spark and Results attribution",snap["at"],w["log"],w["commit"],len(w["rows"]))
    page.get_by_text("Execution logs").click()
    page.get_by_text("Independent samples every",exact=False).wait_for()
    assert w["log"] in page.locator("aside").inner_text()
    assert not errors,errors
    print("PASS logs and no page errors",datetime.now(timezone.utc).isoformat())
    browser.close()
