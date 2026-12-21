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
    page.goto(Path('docs/jewellery.html').resolve().as_uri())
    for width in (1360, 390):
        page.set_viewport_size(dict(width=width, height=920))
        assert page.evaluate('document.body.scrollWidth <= innerWidth')
    page.wait_for_function("Array.from(document.images).every(img=>img.naturalWidth===512)")
    for name in ['Solitaire', 'Halo', 'Trilogy']:
        page.get_by_role('button', name=name+' View 155°').click()
    page.wait_for_function("Array.from(document.images).every(img=>img.complete && img.naturalWidth===512)")
    page.get_by_label('Include Halo').uncheck()
    page.select_option('#scope', '96')
    assert page.locator('#total').inner_text() == '2 designs · 192 PNGs · 2 MP4s'
    page.fill('#notes', 'Private client note')
    def save(selector):
        with page.expect_download() as pending:
            page.click(selector)
        return pending.value.path().read_text(encoding='utf8')
    from jewellery import collection
    designs = json.loads(save('#saveDesign'))
    settings = json.loads(save('#savePlan'))
    jobs = collection(designs, settings, Path(temp))
    assert [j['ring']['design'] for j in jobs.values()] == ['solitaire', 'trilogy']
    assert all(len(j['shots']) == 96 and j['size'] == 1080 for j in jobs.values())
    assert 'Private client note' in save('#saveBrief')
    for name in ['Solitaire', 'Trilogy']:
        page.get_by_label('Include '+name).uncheck()
    assert page.locator('#saveDesign').is_disabled()
    browser.close()
