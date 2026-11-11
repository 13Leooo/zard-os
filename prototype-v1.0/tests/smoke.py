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
    page.goto('http://127.0.0.1:8001/')
    assert ':' in page.locator('#lock-time').inner_text()
    assert '月' in page.locator('#date').inner_text()
    assert '100%' in page.locator('#battery').inner_text()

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
    page.locator('#power-off').click()
    expect(page.locator('#power-result')).to_contain_text('電源オフ')
    page.locator('#restart').click()
    expect(page.locator('#power-result')).to_contain_text('再起動')
    page.keyboard.press('Escape')
    expect(page.locator('#power-menu')).not_to_be_visible()
    page.locator('#power-button').click()
    page.locator('#close-power').click()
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
    mobile.locator('#lock-button').tap()
    expect(mobile.locator('#unlock')).to_be_visible()
    mobile.locator('#unlock').tap()
    expect(mobile.locator('#home')).to_have_class('screen active')
    print('PASS real touch swipe and settings tap')
    browser.close()
