"""Edge Dock UI contract tests. Native bridge is mocked; not device tests."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright, expect

def edit_dock(page, selector='#open-apps'):
    button = page.locator(selector)
    button.scroll_into_view_if_needed()
    box = button.bounding_box()
    page.mouse.move(box['x'] + box['width'] / 2, box['y'] + box['height'] / 2)
    page.mouse.down()
    page.wait_for_timeout(600)
    page.mouse.up()
    expect(page.locator('#dock-editor')).to_have_class('screen active')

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
        expect(page.locator('#home #open-settings, #home #open-apps')).to_have_count(2)
        expect(page.locator('#edit-dock')).to_have_count(0)
        edit_dock(page)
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
        # Screen navigation must preserve the saved values and their displayed order.
        saved_order = ['test/.App1', 'test/.App2']
        page.locator('#dock-back').tap()
        for entry, back in [('#open-settings', '#back'), ('#open-apps', '#apps-back')]:
            page.locator(entry).tap()
            page.locator(back).tap()
            assert page.evaluate('JSON.parse(ZardAndroid.getDock())') == saved_order
            assert page.locator('#dock-icons button').evaluate_all('(els) => els.map(el => el.ariaLabel)') == ['Beta', '<script>Gamma</script>']
        # This reload tests only the UI contract against mock storage, not Android process death.
        page.reload()
        page.locator('#unlock').tap()
        expect(page.locator('#dock-icons button')).to_have_count(2)
        assert page.locator('#dock-icons button').evaluate_all('(els) => els.map(e => e.ariaLabel)') == ['Beta', '<script>Gamma</script>']
        page.locator('#dock-icons button').first.tap()
        assert page.evaluate('calls') == ['test/.App1']
        edit_dock(page, '#dock-icons button:first-child')
        assert page.evaluate('calls') == ['test/.App1']
        expect(page.locator('#dock-selected li')).to_have_count(2)
        page.locator('#dock-back').tap()
        page.locator('#dock-icons button').first.tap()
        assert page.evaluate('calls') == ['test/.App1', 'test/.App1']
        assert page.locator('#dock-icons img').first.evaluate('(img) => img.complete && img.naturalWidth > 0')
        # Native resume refresh removes missing activities without changing remaining order.
        page.evaluate('apps = apps.filter(a => a.component !== "test/.App1"); refreshAndroidState()')
        expect(page.locator('#dock-icons button')).to_have_count(1)
        expect(page.locator('#dock-icons button')).to_have_attribute('aria-label', '<script>Gamma</script>')
        assert page.evaluate('JSON.parse(ZardAndroid.getDock())') == saved_order
        # A short dock starts at the top, not the middle.
        for width, height in [(384, 824), (824, 384)]:
            page.set_viewport_size({'width': width, 'height': height})
            page.emulate_media(reduced_motion='reduce')
            # Wait for the preceding screen transition before measuring absolute positions.
            page.wait_for_function("document.querySelector('#home').getAnimations().length === 0")
            dock = page.locator('#edge-dock').bounding_box()
            icon = page.locator('#dock-icons button').first.bounding_box()
            assert dock['y'] == 12 and abs(icon['y'] - dock['y'] - 50) < 1
            settings = page.locator('#open-settings').bounding_box()
            assert abs(settings['y'] - icon['y'] - icon['height'] - 6) < 1
        # This Chromium lacks CDP safe-area emulation. Substitute env() values
        # in the loaded CSS rules for layout verification only; restore afterwards.
        page.evaluate("""() => {
          window.safeAreaStyles = [...document.querySelector('link[href="android.css"]').sheet.cssRules]
            .filter(rule => rule.style).map(rule => [rule, rule.style.cssText]);
          for (const [rule, original] of safeAreaStyles) {
            let value = original;
            for (const [side, pixels] of Object.entries({top: 28, left: 20, right: 16, bottom: 24})) {
              value = value.replaceAll(`env(safe-area-inset-${side})`, `${pixels}px`);
            }
            rule.style.cssText = value;
          }
        }""")
        for width, height in [(384, 824), (824, 384)]:
            page.set_viewport_size({'width': width, 'height': height})
            page.wait_for_function("document.querySelector('#edge-dock').getBoundingClientRect().top === 28")
            dock = page.locator('#edge-dock').bounding_box()
            icon = page.locator('#dock-icons button').first.bounding_box()
            assert dock['x'] == 20 and dock['y'] + dock['height'] <= height - 24
            assert abs(icon['y'] - dock['y'] - 50) < 1
        page.evaluate('safeAreaStyles.forEach(([rule, original]) => { rule.style.cssText = original; })')
        print('PASS top alignment and nonzero safe-area insets in portrait/landscape')
        # Zero to four favorites use only their content height; more cap at four.
        page.evaluate('apps = Array.from({length: 10}, (_, i) => ({label: `Count ${i}`, component: `test/.Count${i}`}))')
        for width, height in [(384, 824), (824, 384), (568, 220)]:
            page.set_viewport_size({'width': width, 'height': height})
            for count in [0, 1, 4, 5, 10]:
                page.evaluate('(count) => { ZardAndroid.saveDock(JSON.stringify(apps.slice(0, count).map(a => a.component))); refreshAndroidState(); }', count)
                dock = page.locator('#edge-dock').bounding_box()
                first = page.locator('#open-apps').bounding_box()
                last = page.locator('#open-settings').bounding_box()
                assert first['y'] == 12 and last['y'] + last['height'] <= height - 12
                assert first['height'] == last['height'] == 44
                expected = min(194, count * 44 + max(0, count - 1) * 6, height - 24 - 100) if count else 0
                actual = page.locator('#dock-icons').evaluate('(el) => el.clientHeight')
                assert actual == expected, (width, height, count, actual, expected)
                assert abs(dock['height'] - (94 if count == 0 else 100 + expected)) < 1
                assert page.evaluate('JSON.parse(ZardAndroid.getDock()).length') == count
                if count >= 5:
                    fixed = [first, last]
                    page.locator('#dock-icons button').last.scroll_into_view_if_needed()
                    assert fixed == [page.locator(s).bounding_box() for s in ['#open-apps', '#open-settings']]
                    page.locator('#dock-icons button').last.tap()
                    assert page.evaluate('calls.at(-1)') == f'test/.Count{count - 1}'
            print('PASS content height, four-favorite cap and scrolling for 0/1/4/5/10', width, height)
        # Touch scrolling cancels the pending hold and never launches an app.
        page.set_viewport_size({'width': 384, 'height': 824})
        page.locator('#dock-icons').evaluate('(el) => { el.scrollTop = 0; }')
        scroll_box = page.locator('#dock-icons').bounding_box()
        touch = page.context.new_cdp_session(page)
        before = page.evaluate('calls.length')
        x, y = scroll_box['x'] + 22, scroll_box['y'] + scroll_box['height'] - 20
        touch.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': y}]})
        for delta in range(10, 121, 10):
            touch.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x, 'y': y - delta}]})
            page.wait_for_timeout(20)
        page.wait_for_timeout(650)
        touch.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        expect(page.locator('#home')).to_have_class('screen active')
        assert page.evaluate('calls.length') == before
        assert page.locator('#dock-icons').evaluate('(el) => el.scrollTop > 0')
        # Also suppress a click delivered after a moved/cancelled pointer sequence.
        button = page.locator('#dock-icons button').first
        button.dispatch_event('pointerdown', {'isPrimary': True, 'button': 0, 'clientX': 30, 'clientY': 90})
        button.dispatch_event('pointermove', {'clientX': 30, 'clientY': 60})
        page.wait_for_timeout(600)
        button.dispatch_event('pointerup')
        button.dispatch_event('click')
        assert page.evaluate('calls.length') == before
        expect(page.locator('#home')).to_have_class('screen active')
        print('PASS real touch scrolling and moved-pointer click/long-press suppression')
        # Many apps must scroll within the dock, including in landscape.
        page.evaluate('''apps = Array.from({length: 24}, (_,i) => ({label: `App ${i}`, component: `test/.Many${i}`}));
          ZardAndroid.saveDock(JSON.stringify(apps.map(a => a.component))); refreshAndroidState();''')
        for width, height in [(384, 824), (824, 384), (320, 568), (568, 280)]:
            saved_before_rotation = page.evaluate('ZardAndroid.getDock()')
            page.evaluate('window.favoriteBeforeRotation = document.querySelector("#dock-icons button")')
            page.set_viewport_size({'width': width, 'height': height})
            assert page.evaluate('favoriteBeforeRotation === document.querySelector("#dock-icons button")')
            assert page.evaluate('ZardAndroid.getDock()') == saved_before_rotation
            page.emulate_media(reduced_motion='reduce')
            fixed_before = [page.locator(selector).bounding_box() for selector in ['#open-apps', '#open-settings']]
            assert page.locator('#dock-icons').evaluate('(el) => el.scrollHeight > el.clientHeight')
            page.locator('#dock-icons button').last.scroll_into_view_if_needed()
            assert fixed_before == [page.locator(selector).bounding_box() for selector in ['#open-apps', '#open-settings']]
            page.locator('#dock-icons button').last.tap()
            assert page.evaluate('calls.at(-1)') == 'test/.Many23'
            dock = page.locator('#edge-dock').bounding_box()
            clock = page.locator('.home-clock').bounding_box()
            assert dock['x'] >= 10 and dock['y'] >= 0 and dock['y'] + dock['height'] <= height
            assert dock['x'] + dock['width'] <= clock['x']
            expect(page.locator('#open-apps')).to_be_in_viewport()
            expect(page.locator('#open-settings')).to_be_in_viewport()
            page.locator('#side-toggle').tap()
            right = page.locator('#side-controls').bounding_box()
            assert dock['x'] + dock['width'] < right['x']
            page.locator('#side-toggle').tap()
            edit_dock(page)
            assert page.locator('#dock-editor').evaluate('(el) => el.scrollWidth <= el.clientWidth')
            # Fixed routes stay accessible even with a long selected list.
            page.locator('#dock-back').tap()
            page.locator('#open-settings').tap()
            expect(page.locator('#settings')).to_have_class('screen active')
            page.locator('#back').tap()
            expect(page.locator('#open-apps')).to_be_focused()
            page.locator('#open-apps').tap()
            expect(page.locator('#apps')).to_have_class('screen active')
            page.locator('#app-list button').last.click()
            assert page.evaluate('calls.at(-1)') == 'test/.Many23'
            page.locator('#apps-back').tap()
            edit_dock(page)
            page.locator('#dock-back').tap()
            print('PASS dock scroll, editor, right controls and viewport', width, height)
        edit_dock(page)
        for i in range(24):
            page.get_by_role('button', name=f'App {i}を削除', exact=True).click()
        page.reload()
        page.locator('#unlock').tap()
        expect(page.locator('#dock-icons button')).to_have_count(0)
        assert page.evaluate('JSON.parse(ZardAndroid.getDock())') == []
        # Empty dock: settings sits directly after the all-apps button, still editable.
        all_apps = page.locator('#open-apps').bounding_box()
        settings = page.locator('#open-settings').bounding_box()
        assert abs(settings['y'] - all_apps['y'] - all_apps['height'] - 6) < 1
        # Real touch events also recognize the long press without opening all apps.
        session = page.context.new_cdp_session(page)
        box = page.locator('#open-apps').bounding_box()
        session.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': box['x'] + 22, 'y': box['y'] + 22}]})
        page.wait_for_timeout(650)
        session.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
        expect(page.locator('#dock-editor')).to_have_class('screen active')
        expect(page.locator('#dock-selected li')).to_have_count(0)
        page.locator('#dock-back').tap()
        # Cancelled pointer/scroll gestures must not become long presses.
        page.locator('#open-apps').dispatch_event('pointerdown', {'isPrimary': True, 'button': 0, 'clientX': 30, 'clientY': 30})
        page.locator('#open-apps').dispatch_event('pointercancel')
        page.wait_for_timeout(600)
        page.locator('#open-apps').dispatch_event('pointerup')
        expect(page.locator('#home')).to_have_class('screen active')
        page.locator('#open-apps').focus()
        page.keyboard.press('F2')
        expect(page.locator('#dock-editor')).to_have_class('screen active')
        # Corrupt data is reported without silently overwriting it or breaking other screens.
        for raw in ['{not-json', '{}', 'null', '"not-an-array"']:
            page.evaluate('(raw) => localStorage.setItem("mock-native-dock", raw)', raw)
            page.reload()
            page.locator('#unlock').tap()
            edit_dock(page)
            expect(page.locator('#dock-status')).to_have_text('Dockを読み込めませんでした。お気に入りを初期化して復旧できます。')
            assert page.evaluate('ZardAndroid.getDock()') == raw
            page.locator('#dock-back').tap()
            for entry, back in [('#open-settings', '#back'), ('#open-apps', '#apps-back')]:
                page.locator(entry).tap()
                page.locator(back).tap()
        # Stale IDs and duplicates affect presentation only; remaining order is stable.
        raw = '["test/.App1","missing/.Removed","test/.App1","test/.App2"]'
        page.evaluate('(raw) => localStorage.setItem("mock-native-dock", raw)', raw)
        page.reload()
        page.locator('#unlock').tap()
        expect(page.locator('#dock-icons button')).to_have_count(2)
        assert page.locator('#dock-icons button').evaluate_all('(els) => els.map(el => el.ariaLabel)') == ['Beta', '<script>Gamma</script>']
        assert page.evaluate('ZardAndroid.getDock()') == raw
        print('PASS navigation persistence, corrupt-data error handling and unchanged stored stale/duplicate IDs')
        assert not errors, errors
        browser.close()
        print('PASS add/remove/reorder/launch/reload/empty persistence, missing app, failed save, safe labels and icons')
finally:
    server.shutdown()
    server.server_close()
