"""Volume overlay UI tests; native AudioManager calls are mocked."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args): pass
server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(root / 'app/src/main/assets/ui')))
Thread(target=server.serve_forever, daemon=True).start()
try:
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path='/usr/bin/chromium')
        page = browser.new_page(viewport={'width': 384, 'height': 824})
        page.clock.install()
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.add_init_script('''
          window.state = {volume: 40, battery: 60, lockEnabled: false, volumeFixed: false};
          window.calls = [];
          window.ZardAndroid = {
            getState: () => JSON.stringify(state), getApps: () => '[]', getDock: () => '[]',
            changeMediaVolume: direction => {
              calls.push(direction);
              if (!state.volumeFixed) state.volume = Math.max(0, Math.min(100, state.volume + direction * 10));
              return JSON.stringify(state);
            }
          };
        ''')
        page.goto(f'http://127.0.0.1:{server.server_port}/')
        page.emulate_media(reduced_motion='reduce')
        page.locator('#unlock').click()
        expect(page.locator('#volume-feedback')).to_be_hidden()
        page.locator('#side-toggle').click()
        page.locator('#volume-up').click()
        expect(page.locator('#volume-percent')).to_have_text('50%')
        assert page.locator('#volume-level').evaluate('(el) => el.value') == 50
        page.clock.run_for(1500)
        expect(page.locator('#volume-feedback')).to_be_visible()
        page.locator('#volume-down').click()
        expect(page.locator('#volume-percent')).to_have_text('40%')
        # Leave room for browser action time while checking the two-second deadline.
        page.clock.run_for(1800)
        expect(page.locator('#volume-feedback')).to_be_visible()
        page.clock.run_for(300)
        expect(page.locator('#volume-feedback')).to_be_hidden()
        assert page.evaluate('calls') == [1, -1]
        # External state refresh changes the value, but does not open the overlay.
        page.evaluate('state.volume = 75; refreshAndroidVolume()')
        expect(page.locator('#volume-percent')).to_have_text('75%')
        expect(page.locator('#volume-feedback')).to_be_hidden()
        for value, selector in [(0, '#volume-down'), (100, '#volume-up')]:
            page.evaluate('(value) => { state.volume = value; refreshAndroidVolume(); }', value)
            page.locator(selector).click()
            expect(page.locator('#volume-percent')).to_have_text(f'{value}%')
            assert page.locator('#volume-level').evaluate('(el) => el.value') == value
        page.evaluate('state.volumeFixed = true; refreshAndroidVolume()')
        page.locator('#volume-down').click()
        expect(page.locator('#volume-note')).to_have_text('この端末の音量は固定されています')
        expect(page.locator('#volume-percent')).to_have_text('100%')
        page.evaluate('state.volumeFixed = false')
        for width, height in [(384, 824), (824, 384), (320, 568), (568, 280)]:
            page.set_viewport_size({'width': width, 'height': height})
            page.locator('#volume-down').click()
            overlay = page.locator('#volume-feedback').bounding_box()
            dock = page.locator('#edge-dock').bounding_box()
            controls = page.locator('#side-controls').bounding_box()
            assert overlay['x'] >= dock['x'] + dock['width']
            assert overlay['x'] + overlay['width'] <= controls['x']
            assert overlay['y'] >= 0 and overlay['y'] + overlay['height'] <= height
            assert page.locator('#volume-feedback').evaluate('(el) => getComputedStyle(el).pointerEvents') == 'none'
            assert page.locator('#volume-feedback').evaluate('(el) => el.scrollWidth <= el.clientWidth')
            # A point inside the visible overlay must hit the underlying screen.
            assert page.evaluate('(b) => !document.elementFromPoint(b.x + 5, b.y + 5).closest("#volume-feedback")', overlay)
        page.clock.run_for(2000)
        expect(page.locator('#volume-feedback')).to_be_hidden()
        assert not errors, errors
        browser.close()
        print('PASS volume +/- and real-state contract, repeated-input timer, 0/100, fixed volume, rotation, Dock separation and touch pass-through')
finally:
    server.shutdown(); server.server_close()
