"""Exercise two browser tabs against a throwaway local order database."""
import socket
from tempfile import TemporaryDirectory
from threading import Thread
from time import monotonic, sleep

from playwright.sync_api import sync_playwright, expect
import uvicorn

from orders import create_app
from tests.test_orders import ADMIN, model


def check(browser, url):
    operator = browser.new_page()
    operator.goto(url+'/desk/')
    operator.click('[data-tab=admin]')
    operator.fill('#operator',ADMIN)
    operator.get_by_text('Load orders').click()
    operator.click('#issue')
    expect(operator.locator('#private')).to_be_visible()
    invite = operator.locator('#private').input_value()
    client = browser.new_page(viewport={'width':390, 'height':850})
    client.goto(url)
    client.get_by_text('Order desk',exact=True).click()
    client.fill('#invite',invite)
    client.locator('input[name=email]').fill('customer@example.org')
    client.locator('input[type=file]').set_input_files(
        dict(name='sample.glb',mimeType='model/gltf-binary',buffer=model()))
    client.get_by_text('Submit request',exact=False).click()
    expect(client.locator('#detail h3').first).to_have_text('Received')
    assert client.evaluate('document.body.scrollWidth <= innerWidth')
    with client.expect_download() as receipt:
        client.click('#receipt')
    assert client.locator('#key').input_value() in receipt.value.path().read_text()
    operator.get_by_text('Load orders').click()
    operator.locator('#queue input').fill('79.50')
    operator.locator('#queue textarea').fill('Twelve stills in five days, one revision')
    operator.get_by_text('Publish quote').click()
    expect(operator.locator('#queue h3')).to_have_text('Quoted')
    client.get_by_text('Check status').click()
    expect(client.locator('#detail strong')).to_have_text('$79.50 USD')
    client.once('dialog',lambda dialog: dialog.accept())
    client.get_by_text('Approve quote').click()
    expect(client.locator('#detail h3').first).to_have_text('Approved')
    client.get_by_text('Start demo checkout').click()
    client.get_by_text('Simulate payment').click()
    with client.expect_download() as invoice:
        client.get_by_text('Download test invoice').click()
    assert 'USD 79.50' in invoice.value.path().read_text()
    operator.get_by_text('Load orders').click()
    for stage in ('Rendering','Ready','Delivered'):
        operator.get_by_text('Mark '+stage).click()
    expect(operator.locator('#queue h3')).to_have_text('Delivered')
    operator.click('#lock')
    expect(operator.locator('#queue')).to_be_empty()
    client.get_by_text('Check status').click()
    expect(client.locator('#detail h3').first).to_have_text('Delivered')


with TemporaryDirectory() as directory, socket.socket() as sock, sync_playwright() as p:
    sock.bind(('127.0.0.1',0))
    port = sock.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(create_app(directory, ADMIN),log_level='warning'))
    thread = Thread(target=server.run, kwargs={'sockets':[sock]}, daemon=True)
    thread.start()
    try:
        deadline = monotonic()+10
        while not server.started and monotonic()<deadline:
            sleep(.05)
        assert server.started
        browser = p.chromium.launch()
        check(browser,f'http://127.0.0.1:{port}')
        browser.close()
    finally:
        server.should_exit = True
        thread.join(5)
