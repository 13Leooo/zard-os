"""Edge Dock UI contract tests. Native bridge is mocked; not device tests."""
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
        page = browser.new_page(viewport={'width': 384, 'height': 824}, has_touch=True)
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.add_init_script('''
          window.calls = [];
          window.apps = ['Alpha', 'Beta', '<script>Gamma</script>'].map((label, i) => ({
            label, component: `test/.App${i}`, icon: 'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aN1sAAAAASUVORK5CYII='
          }));
          window.ZardAndroid = {
            getState: () => JSON.stringify({volume: 40, battery: 67, lockEnabled: false}),
            getApps: () => JSON.stringify(apps),
            getDock: () => localStorage.getItem('mock-native-dock') || '[]',
            saveDock: value => { if(window.failSave) return false; localStorage.setItem('mock-native-dock', value); return true; },
            launchApp: id => calls.push(id)
          };
        ''')
        page.goto(f'http://127.0.0.1:{server.server_port}/')
        page.locator('#unlock').tap()
        page.locator('#edit-dock').tap()
        expect(page.locator('#dock-status')).to_have_text('アプリを追加してください')
        for label in ['Alpha', 'Beta', '<script>Gamma</script>']:
            page.get_by_role('button', name=label + 'を追加', exact=True).tap()
        expect(page.locator('#dock-selected li')).to_have_count(3)
        assert page.locator('#dock-selected script').count() == 0
        page.get_by_role('button', name='Betaを上へ', exact=True).tap()
        assert page.evaluate('JSON.parse(ZardAndroid.getDock())') == ['test/.App1', 'test/.App0', 'test/.App2']
        page.get_by_role('button', name='Betaを下へ', exact=True).tap()
        page.get_by_role('button', name='Alphaを削除', exact=True).tap()
        assert page.evaluate('JSON.parse(ZardAndroid.getDock())') == ['test/.App1', 'test/.App2']
        page.evaluate('window.failSave = true')
        page.get_by_role('button', name='Betaを削除', exact=True).tap()
        expect(page.locator('#dock-status')).to_contain_text('保存できませんでした')
        expect(page.locator('#dock-selected li')).to_have_count(2)
        page.reload()
        page.locator('#unlock').tap()
        expect(page.locator('#dock-icons button')).to_have_count(2)
        assert page.locator('#dock-icons button').evaluate_all('(els) => els.map(e => e.ariaLabel)') == ['Beta', '<script>Gamma</script>']
        page.locator('#dock-icons button').first.tap()
        assert page.evaluate('calls') == ['test/.App1']
        assert page.locator('#dock-icons img').first.evaluate('(img) => img.complete && img.naturalWidth > 0')
        # Native resume refresh removes missing activities without changing remaining order.
        page.evaluate('apps = apps.filter(a => a.component !== "test/.App1"); refreshAndroidState()')
        expect(page.locator('#dock-icons button')).to_have_count(1)
        # Many apps must scroll within the dock, including in landscape.
        page.evaluate('''apps = Array.from({length: 24}, (_,i) => ({label: `App ${i}`, component: `test/.Many${i}`}));
          ZardAndroid.saveDock(JSON.stringify(apps.map(a => a.component))); refreshAndroidState();''')
        for width, height in [(384, 824), (824, 384), (320, 568), (568, 280)]:
            page.set_viewport_size({'width': width, 'height': height})
            page.emulate_media(reduced_motion='reduce')
            page.locator('#dock-icons button').last.scroll_into_view_if_needed()
            page.locator('#dock-icons button').last.tap()
            assert page.evaluate('calls.at(-1)') == 'test/.Many23'
            dock = page.locator('#edge-dock').bounding_box()
            clock = page.locator('.home-clock').bounding_box()
            assert dock['x'] >= 10 and dock['y'] >= 0 and dock['y'] + dock['height'] <= height
            assert dock['x'] + dock['width'] <= clock['x']
            expect(page.locator('#edit-dock')).to_be_in_viewport()
            page.locator('#side-toggle').tap()
            right = page.locator('#side-controls').bounding_box()
            assert dock['x'] + dock['width'] < right['x']
            page.locator('#side-toggle').tap()
            page.locator('#edit-dock').tap()
            assert page.locator('#dock-editor').evaluate('(el) => el.scrollWidth <= el.clientWidth')
            page.locator('#dock-back').tap()
            print('PASS dock scroll, editor, right controls and viewport', width, height)
        page.locator('#edit-dock').tap()
        for i in range(24):
            page.get_by_role('button', name=f'App {i}を削除', exact=True).click()
        page.reload()
        page.locator('#unlock').tap()
        expect(page.locator('#dock-icons button')).to_have_count(0)
        assert page.evaluate('JSON.parse(ZardAndroid.getDock())') == []
        assert not errors, errors
        browser.close()
        print('PASS add/remove/reorder/launch/reload/empty persistence, missing app, failed save, safe labels and icons')
finally:
    server.shutdown()
    server.server_close()
