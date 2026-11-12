"""Notification UI/bridge contracts. Android notification access requires device tests."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
import subprocess
from playwright.sync_api import sync_playwright, expect

root = Path(__file__).resolve().parents[1]
# Protect the approved v1.2 clock source and CSS byte-for-byte.
base = 'dcaecfb1a4547fb930d9a6655bd84c31a0cac22f'
for name in ['style.css', 'android.css']:
    rel = f'android/app/src/main/assets/ui/{name}'
    assert (root.parent / rel).read_bytes() == subprocess.check_output(['git', 'show', f'{base}:{rel}'], cwd=root.parent)
old_js = subprocess.check_output(['git', 'show', f'{base}:android/app/src/main/assets/ui/app.js'], cwd=root.parent, text=True)
new_js = (root / 'app/src/main/assets/ui/app.js').read_text()
assert old_js[old_js.index('function updateClock()'):old_js.index('const lock =')] == new_js[new_js.index('function updateClock()'):new_js.index('const lock =')]
clock_html = '<div class="home-clock"><time id="home-time"></time></div>'
assert clock_html in (root / 'app/src/main/assets/ui/index.html').read_text()
assert '今日も、あなたのペースで。' not in (root / 'app/src/main/assets/ui/index.html').read_text()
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
          window.permissionRequests = 0;
          window.notificationState = {access: false, connected: false, items: []};
          window.ZardAndroid = {
            getState: () => JSON.stringify({volume: 40, battery: 60, lockEnabled: false}),
            getApps: () => '[]', getDock: () => '[]',
            getNotifications: () => JSON.stringify(notificationState),
            openNotificationAccessSettings: () => { permissionRequests++; },
            onScreenChanged: value => { window.lastScreen = value; }
          };
        ''')
        page.goto(f'http://127.0.0.1:{server.server_port}/')
        page.emulate_media(reduced_motion='reduce')
        expect(page.locator('#lock')).to_have_class('screen active')
        assert page.locator('#lock #notification-preview, #lock #notification-list').count() == 0
        page.locator('#unlock').click()
        expect(page.locator('#notification-preview')).to_contain_text('未許可')
        assert page.evaluate('permissionRequests') == 0
        page.locator('#notification-preview').click()
        expect(page.locator('#notifications')).to_have_class('screen active')
        page.locator('#notification-access').click()
        assert page.evaluate('permissionRequests') == 1
        page.evaluate('notificationState = {access:true, connected:false, items:[]}; refreshNotifications()')
        expect(page.locator('#notifications-status')).to_have_text('通知に接続していません')
        expect(page.locator('#notification-permission')).to_be_hidden()
        page.evaluate('notificationState.connected=true; refreshNotifications()')
        expect(page.locator('#notifications-status')).to_have_text('今は通知はありません')
        expect(page.locator('#notification-list li')).to_have_count(0)
        page.evaluate('''notificationState.items = [
          {key:'old',appName:'Old app',title:'Older',text:'old body',postTime:1},
          {key:'new',appName:'<script>app</script>',title:'Title',text:'<img src=x onerror=alert(1)>',postTime:2,icon:'https://invalid.example/icon'}
        ]; refreshNotifications();''')
        expect(page.locator('#notification-list li')).to_have_count(2)
        expect(page.locator('#notification-list li').first).to_contain_text('<script>app</script>')
        assert page.locator('#notification-list script, #notification-list img, #notification-preview img').count() == 0
        expect(page.locator('#notification-preview')).to_contain_text('<img src=x onerror=alert(1)>')
        page.locator('#notifications-back').click()
        expect(page.locator('#home')).to_have_class('screen active')
        def clock_geometry():
            return page.locator('.home-clock').evaluate('''el => {
              const b=el.getBoundingClientRect(), s=getComputedStyle(el.querySelector('time'));
              return [b.x,b.y,b.width,b.height,s.fontSize,s.fontFamily,s.fontWeight,s.color];
            }''')
        for width,height in [(384,824),(824,384),(320,568),(568,280)]:
            page.set_viewport_size({'width':width,'height':height})
            # Compare the time glyph against the former caption-bearing layout.
            page.evaluate("""() => {
              const caption=document.createElement('p'); caption.textContent='今日も、あなたのペースで。';
              document.querySelector('.home-clock').append(caption);
            }""")
            time_before = page.locator('#home-time').evaluate("""el => {
              const b=el.getBoundingClientRect(), s=getComputedStyle(el);
              return [b.x,b.y,b.width,b.height,s.fontSize,s.fontFamily,s.fontWeight,s.color];
            }""")
            page.locator('.home-clock p').evaluate('(el) => el.remove()')
            assert page.locator('#home-time').evaluate("""el => {
              const b=el.getBoundingClientRect(), s=getComputedStyle(el);
              return [b.x,b.y,b.width,b.height,s.fontSize,s.fontFamily,s.fontWeight,s.color];
            }""") == time_before
            before = clock_geometry()
            page.evaluate("notificationState.items[1].text='長い通知文'.repeat(100); refreshNotifications()")
            expect(page.locator('#notification-preview')).to_be_visible()
            page.wait_for_function('''() => {
              const a=document.querySelector('.home-clock').getBoundingClientRect();
              const b=document.querySelector('#notification-preview').getBoundingClientRect();
              const h=document.querySelector('#home').getBoundingClientRect();
              return Math.abs(b.width-h.width*.32)<1 && Math.abs(b.top-a.bottom-8)<1;
            }''')
            assert clock_geometry() == before
            assert page.locator('.notification-short').evaluate("""el => {
              const s=getComputedStyle(el);
              return s.whiteSpace==='nowrap' && s.textOverflow==='ellipsis' && el.scrollWidth > el.clientWidth;
            }""")
            preview = page.locator('#notification-preview').bounding_box()
            dock = page.locator('#edge-dock').bounding_box()
            assert preview['x'] >= dock['x'] + dock['width']
            assert preview['x'] + preview['width'] <= width
            assert .30 <= preview['width'] / page.locator('#home').bounding_box()['width'] <= .33
            assert preview['y'] + preview['height'] <= height
            page.evaluate('setSideOpen(true)')
            for button in page.locator('#side-controls button').all():
                bounds = button.bounding_box()
                if bounds:
                    assert (preview['x'] + preview['width'] <= bounds['x']
                            or preview['y'] + preview['height'] <= bounds['y']
                            or preview['y'] >= bounds['y'] + bounds['height'])
            page.evaluate('setSideOpen(false)')
            assert page.locator('#notification-preview').evaluate('(el) => el.scrollWidth <= el.clientWidth')
            page.locator('#notification-preview').click()
            expect(page.locator('#notifications')).to_have_class('screen active')
            assert page.locator('#notifications').evaluate('(el) => el.scrollWidth <= el.clientWidth')
            page.evaluate("restoreScreen('notifications')")
            assert page.evaluate('lastScreen') == 'notifications'
            page.evaluate("showScreen('home'); setSideOpen(false)")
            expect(page.locator('#home')).to_have_class('screen active')
        page.evaluate('notificationState.items=[]; refreshNotifications()')
        expect(page.locator('#notification-preview .notification-empty-comment')).to_have_count(1)
        page.evaluate('notificationState.access=false; refreshNotifications()')
        expect(page.locator('#notification-preview')).to_contain_text('未許可')
        expect(page.locator('#notification-list li')).to_have_count(0)
        page.evaluate("""notificationState = {access:true,connected:true,items:[{
          key:'icon',appName:'Icon app',title:'Title',text:'body',postTime:3,
          icon:'data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aN1sAAAAASUVORK5CYII='
        }]}; refreshNotifications();""")
        expect(page.locator('#notification-preview img')).to_have_count(1)
        page.wait_for_function("document.querySelector('#notification-preview img').complete && document.querySelector('#notification-preview img').naturalWidth > 0")
        page.evaluate("showScreen('lock')")
        expect(page.locator('#notification-preview')).to_be_hidden()
        expect(page.locator('#notification-list')).to_be_hidden()
        assert page.evaluate('localStorage.length + sessionStorage.length') == 0
        page.evaluate("showScreen('home')")
        page.evaluate("() => { ZardAndroid.getNotifications = () => { throw new Error('unavailable'); }; refreshNotifications(); }")
        expect(page.locator('#notification-preview')).to_have_text('通知を取得できません')
        assert not errors, errors
        browser.close()
        print('PASS permission/empty/disconnected states, newest preview, safe text, clock invariance, layouts, restoration and revocation')
finally:
    server.shutdown(); server.server_close()
