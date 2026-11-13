"""Recovery UI contract tests with mocked native storage; not Android disk-I/O tests."""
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
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.add_init_script('''
          window.saveCalls = [];
          window.ZardAndroid = {
            getState: () => JSON.stringify({volume: 40, battery: 60, lockEnabled: false}),
            getApps: () => JSON.stringify([{label: 'Alpha', component: 'test/.Alpha'}]),
            getDock: () => localStorage.getItem('mock-native-dock') ?? '[]',
            saveDock: raw => {
              saveCalls.push(raw);
              if (window.failSave) return false;
              localStorage.setItem('mock-native-dock', raw);
              return true;
            }
          };
        ''')
        url = f'http://127.0.0.1:{server.server_port}/'
        page.goto(url)
        def open_editor(raw):
            page.evaluate('(raw) => localStorage.setItem("mock-native-dock", raw)', raw)
            page.reload()
            page.emulate_media(reduced_motion='reduce')
            page.evaluate('openDockEditor()')
            expect(page.locator('#dock-editor')).to_have_class('screen active')
        def start_reset():
            page.locator('#dock-reset').click()
            expect(page.locator('#dock-reset-confirm')).to_be_visible()
            expect(page.locator('#dock-reset-message')).to_have_text('保存されたお気に入りデータを初期化します。この操作は取り消せません。続行しますか？')
        def approve():
            page.locator('#dock-reset-approve').click()
        for raw in ['[]', '["test/.Alpha"]', '["missing/.Removed","test/.Alpha","test/.Alpha"]']:
            open_editor(raw)
            expect(page.locator('#dock-reset')).to_be_hidden()
            assert page.evaluate('saveCalls') == []
            assert page.evaluate('ZardAndroid.getDock()') == raw
        for raw in ['{broken', '{}', 'null', '"text"', '[1]', '[null]', '[{}]', '']:
            open_editor(raw)
            expect(page.locator('#dock-reset')).to_be_visible()
            assert page.evaluate('ZardAndroid.getDock()') == raw
            assert page.evaluate('saveCalls') == []
            start_reset()
            assert page.evaluate('ZardAndroid.getDock()') == raw
            assert page.evaluate('saveCalls') == []
            page.locator('#dock-reset-cancel').click()
            expect(page.locator('#dock-reset-confirm')).to_be_hidden()
            assert page.evaluate('ZardAndroid.getDock()') == raw
            assert page.evaluate('saveCalls') == []
            start_reset()
            approve()
            assert page.evaluate('saveCalls') == ['[]']
            assert page.evaluate('ZardAndroid.getDock()') == '[]'
            expect(page.locator('#dock-reset')).to_be_hidden()
            expect(page.locator('#dock-status')).to_contain_text('初期化しました')
            page.get_by_role('button', name='Alphaを追加', exact=True).click()
            assert page.evaluate('JSON.parse(ZardAndroid.getDock())') == ['test/.Alpha']
            page.reload()
            page.locator('#unlock').click()
            expect(page.locator('#dock-icons button')).to_have_attribute('aria-label', 'Alpha')
        print('PASS valid data hidden, corrupt JSON/structures, cancellation, explicit consent and re-adding')
        open_editor('{failed')
        page.evaluate('window.failSave = true')
        start_reset(); approve()
        expect(page.locator('#dock-status')).to_contain_text('初期化できませんでした')
        expect(page.locator('#dock-reset')).to_be_visible()
        assert page.evaluate('ZardAndroid.getDock()') == '{failed'
        assert page.evaluate('saveCalls') == ['[]']
        page.evaluate('window.failSave = false')
        start_reset(); approve()
        expect(page.locator('#dock-status')).to_contain_text('初期化しました')
        # Double delivery of an old approval cannot write again.
        before = page.evaluate('saveCalls.length')
        page.locator('#dock-reset-approve').evaluate('(button) => button.click()')
        assert page.evaluate('saveCalls.length') == before
        for raw in ['["test/.Alpha"]', '{different-corruption']:
            for before_prompt in [False, True]:
                open_editor('{original')
                if before_prompt:
                    page.evaluate('(raw) => localStorage.setItem("mock-native-dock", raw)', raw)
                start_reset()
                if not before_prompt:
                    page.evaluate('(raw) => localStorage.setItem("mock-native-dock", raw)', raw)
                approve()
                assert page.evaluate('ZardAndroid.getDock()') == raw
                assert page.evaluate('saveCalls') == []
                expect(page.locator('#dock-status')).to_contain_text('初期化せず再読み込み')
                if raw.startswith('['):
                    expect(page.locator('#dock-reset')).to_be_hidden()
                    expect(page.locator('#dock-selected li')).to_have_count(1)
                else:
                    expect(page.locator('#dock-reset')).to_be_visible()
        open_editor('{read-failure')
        start_reset()
        page.evaluate("() => { ZardAndroid.getDock = () => { throw new Error('read failed'); }; }")
        approve()
        expect(page.locator('#dock-status')).to_contain_text('初期化できませんでした')
        assert page.evaluate('localStorage.getItem("mock-native-dock")') == '{read-failure'
        assert page.evaluate('saveCalls') == []
        # Transport/app-list errors must not be mistaken for corrupt saved data.
        for method in ['getDock', 'getApps']:
            open_editor('[]')
            page.evaluate('(method) => { ZardAndroid[method] = () => { throw new Error("unavailable"); }; refreshDock(); }', method)
            expect(page.locator('#dock-reset')).to_be_hidden()
            assert page.evaluate('saveCalls') == []
        for width, height in [(384, 824), (824, 384), (320, 568), (568, 280)]:
            page.set_viewport_size({'width': width, 'height': height})
            open_editor('{layout')
            start_reset()
            assert page.locator('#dock-editor').evaluate('(el) => el.scrollWidth <= el.clientWidth')
            page.locator('#dock-reset-cancel').click()
            page.locator('#dock-back').click()
            page.locator('#open-settings').click()
            page.locator('#back').click()
            page.locator('#open-apps').click()
            expect(page.locator('#app-list button')).to_have_text('Alpha')
            assert page.evaluate('saveCalls') == []
        print('PASS save/read failures, stale approvals, concurrent changes, fixed routes and portrait/landscape')
        assert not errors, errors
        browser.close()
finally:
    server.shutdown()
    server.server_close()
