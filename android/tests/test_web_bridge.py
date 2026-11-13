"""UI/bridge contract checks; native calls are mocked, not Android device tests.
Run: python3 android/tests/test_web_bridge.py (requires Python Playwright + Chromium).
"""
import re
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from threading import Thread
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
app_version = re.search(r'versionName\s*=\s*"([^"]+)"', (root / 'app/build.gradle.kts').read_text()).group(1)
assert (root / 'app/src/main/assets/ui/style.css').read_bytes() == (root.parent / 'prototype-v1.0/style.css').read_bytes()

class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(root / 'app/src/main/assets/ui')))
Thread(target=server.serve_forever, daemon=True).start()
try:
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
        page = browser.new_page(viewport={'width': 390, 'height': 844}, has_touch=True)
        errors = []
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.add_init_script("""
          window.calls = [];
          window.state = {volume: 40, volumeFixed: false, battery: 67, lockEnabled: false};
          window.ZardAndroid = {
            onScreenChanged: screen => { window.lastReportedScreen = screen; },
            getAppVersion: () => window.mockAppVersion,
            getState: () => JSON.stringify(state),
            getApps: () => JSON.stringify([{label: '<img src=x onerror=alert(1)>', component: 'test/.App'}]),
            launchApp: id => calls.push(['launch', id]),
            changeMediaVolume: direction => {
              calls.push(['volume', direction]);
              state.volume = Math.max(0, Math.min(100, state.volume + direction * 10));
              return JSON.stringify(state);
            },
            lockDevice: () => calls.push(['lock']),
            requestLockPermission: () => calls.push(['permission'])
          };
        """)
        page.goto(f'http://127.0.0.1:{server.server_port}/')
        expect(page.locator('#battery')).to_have_text('電池 67%')
        expect(page.locator('#lock-status')).to_have_text('利用不可（未許可）')
        page.locator('#unlock').tap()
        page.locator('#open-apps').tap()
        expect(page.locator('#app-list button')).to_have_text('<img src=x onerror=alert(1)>')
        assert page.locator('#app-list img').count() == 0
        page.locator('#app-list button').tap()
        assert page.evaluate('calls.at(-1)') == ['launch', 'test/.App']
        page.locator('#apps-back').tap()
        page.locator('#open-settings').tap()
        # Use the real Gradle versionName as the bridge contract fixture.
        page.evaluate('(version) => { mockAppVersion = version; refreshAppVersion(); }', app_version)
        expect(page.locator('#app-version')).to_have_text(f'v{app_version}')
        for bad_version in [None, '', '   ', 123, {}]:
            page.evaluate('(value) => { mockAppVersion = value; refreshAppVersion(); }', bad_version)
            expect(page.locator('#app-version')).to_have_text('取得できません')
        page.evaluate("ZardAndroid.getAppVersion = () => { throw new Error('unavailable'); }; refreshAppVersion()")
        expect(page.locator('#app-version')).to_have_text('取得できません')
        page.evaluate('delete ZardAndroid.getAppVersion; refreshAppVersion()')
        expect(page.locator('#app-version')).to_have_text('取得できません')
        # Values are rendered as text, never HTML originating from the bridge.
        page.evaluate("ZardAndroid.getAppVersion = () => '<img src=x onerror=alert(1)>'; refreshAppVersion()")
        expect(page.locator('#app-version')).to_have_text('v<img src=x onerror=alert(1)>')
        assert page.locator('#app-version img').count() == 0
        page.evaluate('(version) => { mockAppVersion = version; ZardAndroid.getAppVersion = () => mockAppVersion; refreshAppVersion(); }', app_version)
        # Informational and unimplemented rows must not impersonate controls.
        rows = page.locator('#settings .settings-list > div')
        assert rows.locator('dt').all_text_contents() == ['ディスプレイ', 'アニメーション', 'サウンド', 'Wi-Fi', 'Bluetooth', '端末ロック', 'システム情報']
        expected_copy = [
            ['表示のみ', 'ダーク固定', 'テーマ切替・明るさ調整は未実装'],
            ['Zard Flow Premium Purple', 'OSの「動きを減らす」設定に対応', 'ON/OFF切替は未実装'],
            ['表示のみ', 'メディア音量', '変更は右側の仮想音量ボタンから'],
            ['未実装', '接続状態の取得・ON/OFF切替はできません'],
            ['未実装', '接続状態の取得・ON/OFF切替はできません'],
            ['動作中（許可時）', 'Androidの端末ロック', '模擬ロック画面への移動とは異なります'],
            ['Zard OS v1.2（開発中）', f'Androidアプリ v{app_version}', 'Androidホーム'],
        ]
        for index, fragments in enumerate(expected_copy):
            for fragment in fragments:
                expect(rows.nth(index)).to_contain_text(fragment)
        assert rows.locator('button, input, select, [role="button"], [role="switch"], a').count() == 1
        assert rows.locator('button').get_attribute('id') == 'grant-lock'
        assert page.locator('.flow-ribbon').first.evaluate('(el) => getComputedStyle(el).animationName') == 'silk-flow'
        for index in [0, 1, 2, 3, 4]:
            before = page.evaluate('calls.length')
            rows.nth(index).locator('dt').tap()
            expect(page.locator('#settings')).to_have_class('screen active')
            assert page.evaluate('calls.length') == before
        # Opening settings re-reads external changes, without rebuilding apps/Dock.
        page.evaluate("window.originalAppButton = document.querySelector('#app-list button'); state.volume = 70")
        page.locator('#back').tap()
        page.locator('#open-settings').tap()
        expect(page.locator('#settings-volume')).to_have_text('70%')
        for level in [0, 100, 25]:
            page.evaluate('(level) => { state.volume = level; refreshAndroidVolume(); }', level)
            expect(page.locator('#settings-volume')).to_have_text(f'{level}%')
            assert page.evaluate("originalAppButton === document.querySelector('#app-list button')")
        page.locator('#side-toggle').tap()
        for level, selector in [(0, '#volume-down'), (100, '#volume-up')]:
            page.evaluate('(level) => { state.volume = level; refreshAndroidVolume(); }', level)
            page.locator(selector).tap()
            expect(page.locator('#settings-volume')).to_have_text(f'{level}%')
        page.locator('#side-toggle').tap()
        # Native onResume continues to use this full state refresh.
        page.evaluate('state.volume = 60; refreshAndroidState()')
        expect(page.locator('#settings-volume')).to_have_text('60%')
        page.evaluate('state.volume = 40; refreshAndroidVolume()')
        page.locator('#grant-lock').tap()
        assert page.evaluate('calls.at(-1)') == ['permission']
        page.locator('#side-toggle').tap()
        page.locator('#volume-up').tap()
        expect(page.locator('#settings-volume')).to_have_text('50%')
        page.locator('#volume-down').tap()
        expect(page.locator('#settings-volume')).to_have_text('40%')
        page.locator('#lock-button').tap()
        assert page.evaluate('calls.at(-1)') == ['lock']
        expect(page.locator('#settings')).to_have_class('screen active')
        page.evaluate('state.lockEnabled = true; state.battery = null; refreshAndroidState()')
        expect(page.locator('#lock-status')).to_have_text('利用可能（許可済み）')
        expect(page.locator('#battery')).to_have_text('電池 --%')
        expect(page.locator('#grant-lock')).not_to_be_visible()
        page.locator('#side-toggle').tap()
        page.locator('#power-button').tap()
        before = page.evaluate('calls.length')
        page.locator('#power-off').tap()
        expect(page.locator('#power-status')).to_contain_text('実際の電源OFF・再起動は行いません')
        page.locator('#power-restart').tap()
        assert page.evaluate('calls.length') == before
        page.locator('#power-lock').tap()
        expect(page.locator('#lock')).to_have_class('screen active')
        page.emulate_media(reduced_motion='reduce')
        assert page.locator('.flow-ribbon').first.evaluate('(el) => getComputedStyle(el).animationName') == 'none'
        assert not errors, errors
        print('PASS Android UI bridge: app list/launch, label escaping, media volume, permission state, lock request, power UI, unchanged Flow')
        touch_session = page.context.new_cdp_session(page)
        # Viewport represents the WebView after native system-bar/cutout insets.
        for width, height in [(384, 776), (768, 1024), (776, 320), (320, 568), (568, 280), (915, 360), (760, 401), (760, 481), (1280, 720)]:
            page.set_viewport_size({'width': width, 'height': height})
            page.reload()
            page.emulate_media(reduced_motion='reduce')
            expect(page.locator('.status-bar')).not_to_be_visible()
            expect(page.locator('.gesture-bar')).not_to_be_visible()
            expect(page.locator('#lock-time')).to_be_visible()
            lock_box = page.locator('#device').bounding_box()
            assert lock_box['width'] == (width if width > height or width < 600 else 480)
            clock_box = page.locator('.lock-clock').bounding_box()
            unlock_box = page.locator('#unlock').bounding_box()
            assert clock_box['y'] + clock_box['height'] <= unlock_box['y']
            for box in [clock_box, unlock_box]:
                assert box['x'] >= 0 and box['y'] >= 0 and box['x'] + box['width'] <= width and box['y'] + box['height'] <= height
            if width > height:
                assert lock_box['x'] == 0
                for box in [clock_box, unlock_box]:
                    assert abs(box['x'] + box['width'] / 2 - width / 2) < 1
            # Exercise the same upward gesture with mouse and real touch events.
            x, start_y, end_y = width / 2, height - 30, height - 190
            page.mouse.move(x, start_y)
            page.mouse.down()
            page.mouse.move(x, end_y, steps=10)
            page.mouse.up()
            expect(page.locator('#home')).to_have_class('screen active')
            page.evaluate("showScreen('lock')")
            touch_session.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': x, 'y': start_y}]})
            for y in range(start_y - 20, end_y - 1, -20):
                touch_session.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': x, 'y': y}]})
                page.wait_for_timeout(20)
            touch_session.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
            expect(page.locator('#home')).to_have_class('screen active')
            page.evaluate("showScreen('lock')")
            expect(page.locator('#unlock')).to_be_visible()
            page.locator('#unlock').focus()
            page.keyboard.press('Enter')
            expect(page.locator('#home')).to_have_class('screen active')
            expect(page.locator('#home-time')).to_be_visible()
            expect(page.locator('#open-apps')).to_be_focused()
            clock = page.locator('.home-clock').bounding_box()
            assert clock['x'] >= 0 and clock['y'] >= 0 and clock['x'] + clock['width'] <= width and clock['y'] + clock['height'] <= height
            device_box = page.locator('#device').bounding_box()
            right_margin = 88 if height <= 480 else 24
            assert abs(clock['y'] - device_box['y'] - 24) < 1
            content_right = page.locator('#device').evaluate('(el) => el.getBoundingClientRect().left + el.clientLeft + el.clientWidth')
            assert abs(content_right - clock['x'] - clock['width'] - right_margin) < 1
            assert page.locator('#home-time').evaluate('(el) => getComputedStyle(el).fontSize') == '54px'
            assert page.locator('#home-time').evaluate('(el) => getComputedStyle(el).fontWeight') == '300'
            assert page.locator('.home-clock').evaluate('(el) => getComputedStyle(el).textAlign') == 'right'
            dock = page.locator('#edge-dock').bounding_box()
            assert dock['x'] + dock['width'] <= clock['x']
            page.locator('#side-toggle').tap()
            for selector in ['#side-controls', '#side-toggle']:
                side = page.locator(selector).bounding_box()
                assert (clock['x'] + clock['width'] <= side['x'] or clock['y'] + clock['height'] <= side['y']), (width, height, clock, side)
            page.locator('#side-toggle').tap()
            expect(page.locator('#home .home-apps')).to_have_count(0)
            for screen in ['home', 'settings', 'apps']:
                page.evaluate('(name) => showScreen(name)', screen)
                expect(page.locator('#' + screen)).to_have_class('screen active')
                device_box = page.locator('#device').bounding_box()
                assert device_box['width'] == (width if width > height or width < 600 else 480)
                if width > height:
                    assert device_box['x'] == 0
                assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
                assert page.locator('.screen.active').evaluate('(el) => el.scrollWidth <= el.clientWidth')
                page.locator('#side-toggle').tap()
                for selector in ['#side-controls', '#side-toggle']:
                    box = page.locator(selector).bounding_box()
                    assert box['x'] >= 0 and box['y'] >= 0 and box['x'] + box['width'] <= width and box['y'] + box['height'] <= height, (selector, box)
                page.locator('#side-toggle').tap()
            print('PASS native-bar UI deduplication and portrait/landscape viewport', width, height)
        # Rotation resizes the same document, without selecting a new screen.
        page.evaluate('window.rotationDevice = device')
        for screen in ['home', 'apps', 'settings', 'lock']:
            page.evaluate('(screen) => showScreen(screen)', screen)
            for width, height in [(384, 824), (824, 384), (384, 824)]:
                page.set_viewport_size({'width': width, 'height': height})
                expect(page.locator('#' + screen)).to_have_class('screen active')
                assert page.evaluate('rotationDevice === device')
                assert page.evaluate('lastReportedScreen') == screen
                assert page.locator('.screen.active').evaluate('(el) => el.scrollWidth <= el.clientWidth')
            print('PASS same-document rotation preserves screen', screen)
        # Native lifecycle tests select the target; these check actual DOM restoration
        # after fresh HTML loads, including both screen layout and bridge reporting.
        for width, height in [(384, 824), (824, 384)]:
            page.set_viewport_size({'width': width, 'height': height})
            for screen in ['home', 'settings', 'apps', 'lock']:
                page.reload()
                page.evaluate('(screen) => restoreScreen(screen)', screen)
                expect(page.locator('#' + screen)).to_have_class('screen active')
                assert page.evaluate('lastReportedScreen') == screen
                assert page.locator('.screen.active').count() == 1
                assert page.locator('.screen:not(.active)').evaluate_all('(els) => els.every(el => el.inert)')
                assert page.locator('.screen.active').evaluate('(el) => el.scrollWidth <= el.clientWidth')
                assert page.locator('.screen.active').evaluate('(el) => el.getAnimations().length') == 0
                # Existing Android Back script and HOME script still return to home.
                page.evaluate("if (powerMenu.open) powerMenu.close(); else { showScreen('home'); setSideOpen(false); }")
                expect(page.locator('#home')).to_have_class('screen active')
                assert page.evaluate('lastReportedScreen') == 'home'
            print('PASS restored screens, no initial transition, Back and bridge reporting', width, height)
        # Model nonzero CSS safe-area values; native system-bar/cutout dispatch is a device check.
        page.evaluate("""() => {
          showScreen('home');
          window.clockSafeStyles = [];
          const visit = rules => {
            for (const rule of rules) {
              if (rule.style) {
                clockSafeStyles.push([rule, rule.style.cssText]);
                let value = rule.style.cssText;
                for (const [side, pixels] of Object.entries({top: 28, right: 16, left: 20, bottom: 24})) {
                  value = value.replaceAll(`env(safe-area-inset-${side})`, `${pixels}px`);
                }
                rule.style.cssText = value;
              }
              if (rule.cssRules) visit(rule.cssRules);
            }
          };
          visit(document.querySelector('link[href="android.css"]').sheet.cssRules);
        }""")
        for width, height in [(384, 824), (824, 384)]:
            page.set_viewport_size({'width': width, 'height': height})
            clock = page.locator('.home-clock').bounding_box()
            device_box = page.locator('#device').bounding_box()
            assert abs(clock['y'] - device_box['y'] - 52) < 1
            right_margin = 104 if height <= 480 else 40
            content_right = page.locator('#device').evaluate('(el) => el.getBoundingClientRect().left + el.clientLeft + el.clientWidth')
            assert abs(content_right - clock['x'] - clock['width'] - right_margin) < 1
        page.evaluate('clockSafeStyles.forEach(([rule, css]) => { rule.style.cssText = css; })')
        print('PASS upper-right home clock typography, side control separation and simulated safe areas')
        page.reload()
        expect(page.locator('#lock')).to_have_class('screen active')
        for invalid in [None, '', 'missing', '<script>alert(1)</script>', {}]:
            page.evaluate('(value) => restoreScreen(value)', invalid)
            expect(page.locator('#lock')).to_have_class('screen active')
        page.locator('#unlock').tap()
        page.locator('#power-button').evaluate('(el) => el.click()')
        page.evaluate("if (powerMenu.open) powerMenu.close(); else { showScreen('home'); setSideOpen(false); }")
        assert not page.locator('#power-menu').evaluate('(el) => el.open')
        expect(page.locator('#home')).to_have_class('screen active')
        assert not errors, errors
        browser.close()
finally:
    server.shutdown()
    server.server_close()
