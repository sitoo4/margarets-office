# Single-origin browser check. Run from the repository root with the app running.
from playwright.sync_api import sync_playwright, expect

ORIGIN="http://127.0.0.1:5196/"
def verify():
    problems=[]
    with sync_playwright() as pw:
        browser=pw.chromium.launch(channel="msedge",args=["--disable-gpu"])
        page=browser.new_page(viewport={"width":1440,"height":920})
        page.set_default_timeout(14000)
        page.on("pageerror",lambda error: problems.append("page"))
        page.on("response",lambda response: problems.append(response.status) if response.status>=400 else None)
        page.on("requestfailed",lambda request:problems.append("failed"))
        page.on("console",lambda msg:problems.append("console") if msg.type=="error" else None)
        def limit(route):
            if route.request.url.startswith(ORIGIN) and route.request.method=="GET":
                route.continue_()
            else:
                problems.append("external or write")
                route.abort()
        page.route("**/*",limit)
        assert page.goto(ORIGIN).status==200
        expect(page.locator(".hotspot-computer")).to_have_count(12)
        expect(page.locator(".seat-badge")).to_have_count(11)
        assert page.locator(".header-date").evaluate("el=>el.tagName")=="SPAN"
        assert page.locator("footer button").count()==1
        expect(page.locator(".header-date")).to_have_text("2026-05-25")
        assert page.locator('.pmo-body textarea').count()==0
        assert not page.locator("textarea,input[type=file]").count()
        page.locator(".hotspot-dashboard").click()
        stats=page.locator(".dashboard-metric")
        expect(stats).to_have_count(3)
        assert [int(x.splitlines()[0])for x in stats.all_inner_texts()]==[57,14,16]
        stats.first.click()
        expect(page.locator(".pmo-row")).to_have_count(59)
        # Stage drill-down counts requirements; two rows contain separate QA and dev contacts.
        page.locator(".panel-close").click()
        for i in range(12):
            page.locator(".hotspot-computer").nth(i).click()
            name=page.locator(".hotspot-computer").nth(i).get_attribute("aria-label").split(" · ")[0]
            expect(page.locator(".pmo-body h2")).to_have_text(name)
            assert page.locator(".pmo-person img").evaluate("async el=>{await el.decode();return el.naturalWidth>0}")
        def queue():
            page.locator("footer button").click()
            expect(page.locator(".pmo-row")).to_have_count(16)
        queue()
        for row in ("43","51"):
            checks=page.locator('[data-ref="R'+row+'"] .check-box')
            expect(checks).to_have_count(2)
            checks.first.click()
            expect(checks.last).to_have_attribute("aria-pressed","false")
        page.reload()
        expect(page.locator(".seat-badge")).to_have_count(11)
        queue()
        expect(page.locator('.pmo-row .check-box[aria-pressed=true]')).to_have_count(0)
        assert not problems,problems
        browser.close()
    print("Office smoke passed: date, stages, map, seats, split conversations, reset and network.")
if __name__=="__main__":
    verify()
