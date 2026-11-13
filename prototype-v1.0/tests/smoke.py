"""Run against the documented server: python3 prototype-v1.0/tests/smoke.py.
Requires Python Playwright and Chromium (test tools only, no app dependencies).
"""
from pathlib import Path
from tempfile import gettempdir
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path='/usr/bin/chromium', headless=True,
                                args=['--no-sandbox'])
    page = browser.new_page(viewport={'width': 390, 'height': 844})
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.add_init_script("Object.defineProperty(navigator, 'getBattery', {value: undefined})")
    page.goto('http://127.0.0.1:8001/')
    assert ':' in page.locator('#lock-time').inner_text()
    assert '月' in page.locator('#date').inner_text()
    expect(page.locator('#battery')).to_have_text('電池 --%')
    expect(page.locator('#side-controls')).not_to_be_visible()
    expect(page.locator('#side-toggle')).to_have_attribute('aria-expanded', 'false')

    def mouse_swipe(dx, dy):
        page.mouse.move(170, 450)
        page.mouse.down()
        page.mouse.move(170 + dx, 450 + dy, steps=10)
        page.mouse.up()

    mouse_swipe(0, -60)
    assert page.locator('#device').get_attribute('data-screen') == 'lock'
    mouse_swipe(160, -110)
    assert page.locator('#device').get_attribute('data-screen') == 'lock'
    mouse_swipe(0, -150)
    expect(page.locator('#home')).to_have_class('screen active')
    assert page.locator('#lock').evaluate('(el) => el.inert')
    page.locator('#open-settings').click()
    expect(page.locator('#settings')).to_have_class('screen active')
    page.locator('#side-toggle').click()
    expect(page.locator('#side-controls')).to_be_visible()
    expect(page.locator('#settings-volume')).to_have_text('50%')
    page.locator('#volume-up').click()
    expect(page.locator('#settings-volume')).to_have_text('60%')
    for _ in range(12):
        page.locator('#volume-up').click()
    expect(page.locator('#settings-volume')).to_have_text('100%')
    for _ in range(12):
        page.locator('#volume-down').click()
    expect(page.locator('#settings-volume')).to_have_text('0%')
    page.locator('#back').click()
    expect(page.locator('#home')).to_have_class('screen active')
    page.locator('#power-button').click()
    expect(page.locator('#power-menu')).to_be_visible()
    page.locator('#close-power').click()
    expect(page.locator('#power-menu')).not_to_be_visible()
    expect(page.locator('#home')).to_have_class('screen active')
    page.locator('#power-button').click()
    page.keyboard.press('Escape')
    expect(page.locator('#power-menu')).not_to_be_visible()
    page.locator('#power-button').click()
    page.locator('#power-lock').click()
    expect(page.locator('#lock')).to_have_class('screen active')
    expect(page.locator('#side-controls')).not_to_be_visible()
    page.locator('#unlock').click()
    page.locator('#side-toggle').click()
    page.locator('#side-toggle').click()
    expect(page.locator('#side-controls')).not_to_be_visible()
    page.locator('#side-toggle').click()
    page.locator('#lock-button').click()
    expect(page.locator('#lock')).to_have_class('screen active')
    expect(page.locator('#unlock')).to_be_visible()
    page.locator('#unlock').focus()
    expect(page.locator('#unlock')).to_be_focused()
    page.keyboard.press('Enter')
    expect(page.locator('#home')).to_have_class('screen active')
    page.emulate_media(reduced_motion='reduce')
    assert page.locator('.flow div').first.evaluate('(el) => getComputedStyle(el).animationName') == 'none'
    page.screenshot(path=str(Path(gettempdir()) / 'zard-home.png'))
    assert not errors, errors
    print('PASS mouse, keyboard, screen navigation, volume bounds, power mock, reduced motion')

    touch = browser.new_context(viewport={'width': 390, 'height': 844}, has_touch=True, is_mobile=True)
    mobile = touch.new_page()
    mobile.goto('http://127.0.0.1:8001/')
    session = touch.new_cdp_session(mobile)
    session.send('Input.dispatchTouchEvent', {'type': 'touchStart', 'touchPoints': [{'x': 170, 'y': 450}]})
    # Model a real gesture over multiple frames rather than a zero-duration fling.
    for y in range(430, 249, -20):
        session.send('Input.dispatchTouchEvent', {'type': 'touchMove', 'touchPoints': [{'x': 170, 'y': y}]})
        mobile.wait_for_timeout(20)
    session.send('Input.dispatchTouchEvent', {'type': 'touchEnd', 'touchPoints': []})
    expect(mobile.locator('#home')).to_have_class('screen active')
    mobile.wait_for_function("getComputedStyle(document.querySelector('#home')).opacity === '1'")
    mobile.locator('#open-settings').tap()
    expect(mobile.locator('#settings')).to_have_class('screen active')
    mobile.wait_for_function("getComputedStyle(document.querySelector('#settings')).opacity === '1' && getComputedStyle(document.querySelector('.flow')).opacity === '0.2'")
    expect(mobile.locator('#settings-title')).to_be_visible()
    mobile.screenshot(path=str(Path(gettempdir()) / 'zard-settings.png'))
    mobile.locator('#side-toggle').tap()
    expect(mobile.locator('#side-controls')).to_be_visible()
    mobile.locator('#side-toggle').tap()
    expect(mobile.locator('#side-controls')).not_to_be_visible()
    mobile.locator('#side-toggle').tap()
    mobile.locator('#lock-button').tap()
    expect(mobile.locator('#unlock')).to_be_visible()
    mobile.locator('#unlock').tap()
    expect(mobile.locator('#home')).to_have_class('screen active')
    print('PASS real touch swipe and settings tap')
    # Battery support, live changes, rejected access and malformed data.
    for mode in ['available', 'rejected', 'invalid']:
        context = browser.new_context()
        battery_page = context.new_page()
        script = """
          window.testBattery = new EventTarget();
          testBattery.level = 0.37;
          Object.defineProperty(navigator, 'getBattery', {value: () => Promise.resolve(testBattery)});
        """
        if mode == 'rejected':
            script = "Object.defineProperty(navigator, 'getBattery', {value: () => Promise.reject(new Error('denied'))})"
        if mode == 'invalid':
            script += "testBattery.level = NaN;"
        battery_page.add_init_script(script)
        battery_page.goto('http://127.0.0.1:8001/')
        expect(battery_page.locator('#battery')).to_have_text('電池 37%' if mode == 'available' else '電池 --%')
        if mode == 'available':
            battery_page.evaluate("testBattery.level = .62; testBattery.dispatchEvent(new Event('levelchange'))")
            expect(battery_page.locator('#battery')).to_have_text('電池 62%')
        context.close()
    print('PASS battery unavailable, available, live levelchange, rejection and invalid data')

    for width, height in [(320, 568), (390, 844), (768, 1024), (1280, 720), (844, 390)]:
        page.set_viewport_size({'width': width, 'height': height})
        page.reload()
        page.emulate_media(reduced_motion='reduce')
        for screen, intensity in [('lock', '1'), ('home', '0.45'), ('settings', '0.2')]:
            if screen == 'home':
                page.locator('#unlock').click()
            if screen == 'settings':
                page.locator('#open-settings').click()
            page.wait_for_function("([id, opacity]) => document.querySelector('#device').dataset.screen === id && getComputedStyle(document.querySelector('.flow')).opacity === opacity", arg=[screen, intensity])
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            assert page.locator('#device').evaluate('(el) => getComputedStyle(el).backgroundColor') == 'rgb(0, 0, 0)'
            assert page.locator('.screen.active').evaluate('(el) => el.scrollWidth <= el.clientWidth')
            page.locator('#side-toggle').click()
            box = page.locator('#side-controls').bounding_box()
            assert box['x'] >= 0 and box['y'] + box['height'] <= height
            page.locator('#side-toggle').click()
            page.screenshot(path=str(Path(gettempdir()) / f'zard-{width}-{screen}.png'))
        assert page.locator('.settings-list dt').all_text_contents() == ['ディスプレイ', 'アニメーション', 'サウンド', 'Wi-Fi', 'Bluetooth', 'システム情報']
    assert not errors, errors
    print('PASS 5 viewport sizes, all screen intensities, black background and layout bounds')
    browser.close()
