"""Check the website and pass its exported JSON to the planner."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from renderforge import plan


with sync_playwright() as playwright, TemporaryDirectory() as temp:
    browser = playwright.chromium.launch()
    page = browser.new_page()
    page.goto(Path('docs/index.html').resolve().as_uri())
    page.wait_for_function('previewFrames.every(f => f.naturalWidth === 640)')
    for width in (1360, 390):
        page.set_viewport_size(dict(width=width, height=920))
        assert page.evaluate('document.body.scrollWidth <= innerWidth')
    page.locator('input').press('ArrowRight')
    page.select_option('#views', '24')
    with page.expect_download() as download:
        page.click('#save')
    path = Path(temp) / 'plan.json'
    download.value.save_as(path)
    config = json.loads(path.read_text())
    assert config == dict(views=24, start=0, size=640, samples=8)
    assert len(plan(config)) == 24
    page.get_by_text('Open the sample report', exact=False).click()
    page.locator('article').first.wait_for()
    assert page.locator('article:visible').count() == 12
    page.get_by_label('Show flagged items only').check()
    assert page.locator('article:visible').count() == 6
    assert page.evaluate('document.body.scrollWidth <= innerWidth')
    browser.close()
