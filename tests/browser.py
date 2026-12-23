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
    for width in (1360, 390, 320):
        page.set_viewport_size(dict(width=width,height=900))
        assert page.evaluate('document.body.scrollWidth <= innerWidth')
    assert page.locator('#total').inner_text() == '$79'
    page.click('#next')
    assert page.locator('#angle').inner_text() == '0°'
    page.click('#prev')
    assert page.locator('#angle').inner_text() == '330°'
    page.get_by_role('button', name='Estimate Product spin', exact=False).click()
    page.fill('#products', '3')
    page.fill('#finishes', '2')
    assert page.locator('#total').inner_text() == '$894'
    assert '576 PNGs' in page.locator('#scope').inner_text()
    assert '6 four-second MP4s' in page.locator('#scope').inner_text()
    page.fill('#notes', 'Blue & gold #2 + 50% / café')
    from urllib.parse import parse_qs, urlsplit
    link = urlsplit(page.locator('#draft').get_attribute('href'))
    assert link.scheme == 'mailto' and link.path == page.locator('#contact').inner_text()
    body = parse_qs(link.query)['body'][0]
    assert 'Blue & gold #2 + 50% / café' in body and '$894' in body
    with page.expect_download() as save_brief:
        page.click('#download')
    assert save_brief.value.path().read_bytes().decode() == body
    for choice in ['photo','check']:
        page.select_option('#asset',choice)
        assert page.locator('#total').inner_text() == 'Custom quote'
        assert '$894' not in parse_qs(urlsplit(page.locator('#draft').get_attribute('href')).query)['body'][0]
    for value in ['0','1.5','101','']:
        page.fill('#products',value)
        assert page.locator('#download').is_disabled()
        assert not page.locator('#draft').get_attribute('href')
    page.fill('#products','1')
    page.fill('#finishes','21')
    assert page.locator('#download').is_disabled()
    page.fill('#finishes','1')
    page.select_option('#asset','ready')
    page.select_option('#service','0')
    assert page.locator('#total').inner_text() == '$29'
    page.get_by_text('Try the turntable', exact=False).click()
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
    page.goto(Path('docs/pilot.html').resolve().as_uri())
    assert page.evaluate('document.body.scrollWidth <= innerWidth')
    page.select_option('[name=role]',label='Jewellery')
    page.fill('[name=estimate]','474')
    page.select_option('[name=stage]',label='All three tasks')
    page.select_option('[name=intent]',label='Maybe')
    assert json.loads(save('#feedback button'))['estimate'] == 474
    page.select_option('[name=relationship]', label='Independent')
    page.fill('[name=friction]', '<b>private</b>')
    feedback = json.loads(save('#feedback button'))
    legacy = {k:v for k,v in feedback.items() if k not in ('relationship','responseId')}
    legacy['study'] = 'renderforge-rc1'
    page.goto(Path('docs/results.html').resolve().as_uri())
    page.wait_for_selector('#notes', state='attached')
    assert page.locator('#export').is_disabled()
    items = [feedback, feedback, dict(feedback, intent='Yes'), legacy, legacy,
             dict(legacy, estimate='474'), dict(feedback, responseId='a'*32)]
    page.set_input_files('#files', [
        dict(name=f'{n}.json', mimeType='application/json', buffer=json.dumps(row).encode())
        for n,row in enumerate(items)])
    page.locator("#total", has_text="3").wait_for()
    assert '2 duplicates · 1 invalid · 1 conflicting' in page.inner_text('#status')
    assert page.locator('#notes b').count() == 0
    page.select_option('#group', label='Independent')
    counts = save('#export')
    assert 'private' not in counts and 'responseId' not in counts
    report = json.loads(counts)
    assert report['responses'] == report['correctEstimate'] == 2
    assert report['paidTrialInterest'] == {'Yes':0,'Maybe':2,'No':0}
    for width in (1360, 390):
        page.set_viewport_size(dict(width=width,height=920))
        assert page.evaluate('document.body.scrollWidth <= innerWidth')
    page.click('#reset')
    assert page.inner_text('#total') == '0'
    page.goto(Path('docs/spin.html').resolve().as_uri())
    page.wait_for_function("!document.querySelector('#angle').disabled")
    for width in (1360, 390):
        page.set_viewport_size(dict(width=width,height=920))
        assert page.evaluate('document.body.scrollWidth <= innerWidth')
    for i in range(4):
        page.click('#pick')
        assert page.locator('#pick').is_disabled()
        page.locator('#angle').press('ArrowRight')
    assert page.inner_text('#degrees') == '0°'
    assert page.locator('#pick').is_disabled()
    page.get_by_role('button', name='Remove 330°').click()
    assert page.inner_text('#count') == '3 / 4'
    with page.expect_download() as png:
        page.click('#sheet')
    assert png.value.path().read_bytes()[:8] == b'\x89PNG\r\n\x1a\n'
    page.click('#play')
    page.wait_for_function("document.querySelector('#degrees').textContent!=='330°'")
    page.click('#play')
    page.goto(Path('docs/compare.html').resolve().as_uri())
    page.locator('#proofMeta', has_text='Sample').wait_for()
    assert page.locator('#decision').is_disabled()
    assert json.loads(save('#save'))['demo']
    for width in (1360, 390, 320):
        page.set_viewport_size(dict(width=width, height=920))
        assert page.evaluate('document.body.scrollWidth <= innerWidth')
    page.set_input_files('#photoFile','docs/rings/halo0.webp')
    page.locator('#photoMeta', has_text='Local').wait_for()
    assert page.locator('#decision').is_disabled()
    page.set_input_files('#proofFile','docs/finishes.webp')
    page.locator('#proofMeta', has_text='Local').wait_for()
    page.fill('#sku','TEST-018')
    assert page.locator('#save').is_disabled()
    page.locator('#proof').click()
    page.fill('#note','<b>Adjust the reflection</b>')
    page.click('#add')
    assert page.locator('#list b').count() == 0
    assert page.locator('#decision option').nth(2).is_disabled()
    page.select_option('#decision',label='Request changes')
    report = json.loads(save('#save'))
    assert report['decision'] == 'Request changes' and not report['demo']
    assert report['product'] == 'TEST-018' and report['revision'] == 1
    assert report['images']['proof'] == dict(local=True,width=1152,height=384)
    assert all(abs(v-.5)<.03 for v in report['notes'][0]['point'].values())
    assert 'finishes.webp' not in str(report)
    page.set_input_files('#proofFile',dict(name='bad.png', mimeType='image/png', buffer=b'bad'))
    page.locator('#status',has_text='Image rejected').wait_for()
    assert page.locator('#list li').count() == 1
    page.set_input_files('#proofFile','docs/rings/halo1.webp')
    page.locator('#proofMeta',has_text='512').wait_for()
    assert page.locator('#list li').count() == 0
    assert page.locator('#save').is_disabled()
    page.select_option('#decision',label='Accept proof')
    assert json.loads(save('#save'))['decision'] == 'Accept proof'
    page.fill('#revision','2')
    assert page.locator('#save').is_disabled()
    browser.close()
