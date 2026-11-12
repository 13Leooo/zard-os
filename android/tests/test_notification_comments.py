"""Empty-preview comments and lifecycle UI tests; no Android notification access."""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright, expect

COMMENTS = ['今日も、あなたのペースで。', '新しい一日、新しい可能性。',
            '小さな一歩が、未来を変える。', '自分だけの世界を楽しもう。',
            '今日も素敵な一日を。', '可能性は、無限大。', 'さあ、次の冒険へ。', '未来は、ここから始まる。']
root = Path(__file__).resolve().parents[1]
class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args): pass
server = ThreadingHTTPServer(('127.0.0.1', 0), partial(QuietHandler, directory=str(root / 'app/src/main/assets/ui')))
Thread(target=server.serve_forever, daemon=True).start()
try:
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path='/usr/bin/chromium')
        page = browser.new_page(viewport={'width':384,'height':824}, reduced_motion='no-preference')
        errors=[]
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.add_init_script('''
          window.state={access:true,connected:true,items:[]};
          window.ZardAndroid={getState:()=>JSON.stringify({volume:40,battery:60,lockEnabled:false}),
            getApps:()=>'[]',getDock:()=>'[]',getNotifications:()=>JSON.stringify(state)};
        ''')
        page.goto(f'http://127.0.0.1:{server.server_port}/')
        page.locator('#unlock').click()
        comment=page.locator('.notification-empty-comment')
        expect(comment).to_have_count(1)
        assert page.evaluate('emptyNotificationComments')==COMMENTS
        page.wait_for_function('() => commentAnimation !== null && commentAnimation.effect.getComputedTiming().duration === 8000')
        # Advancing to completion tests the real finished callback without an eight-second sleep.
        for _ in range(12):
            before=comment.inner_text()
            page.evaluate('commentAnimation.finish()')
            expect(comment).not_to_have_text(before)
            assert comment.inner_text() in COMMENTS
        # Native refreshes do not choose a new phrase midway through a pass.
        before=comment.inner_text()
        page.evaluate('refreshNotifications();refreshNotifications()')
        expect(comment).to_have_text(before)
        for width,height in [(384,824),(824,384),(320,568),(568,280)]:
            page.set_viewport_size({'width':width,'height':height})
            page.wait_for_function('() => Math.abs(document.querySelector("#notification-preview").getBoundingClientRect().width - innerWidth*.32)<1')
            assert page.locator('#notification-preview-content').evaluate("el=>getComputedStyle(el).overflowX==='hidden'")
            assert page.locator('#notification-preview').evaluate('el=>el.scrollWidth<=el.clientWidth')
        # Hidden screens, background visibility, and page suspension cancel all comment animations.
        for screen in ['notifications','settings','apps','lock']:
            page.evaluate('(screen)=>showScreen(screen)',screen)
            page.wait_for_function('() => commentAnimation===null')
            assert comment.evaluate('el=>el.getAnimations().length')==0
            page.evaluate("showScreen('home')")
            page.wait_for_function('() => commentAnimation!==null')
        page.evaluate("Object.defineProperty(document,'hidden',{configurable:true,value:true});document.dispatchEvent(new Event('visibilitychange'))")
        assert page.evaluate('commentAnimation===null')
        page.evaluate("Object.defineProperty(document,'hidden',{configurable:true,value:false});document.dispatchEvent(new Event('visibilitychange'))")
        page.wait_for_function('() => commentAnimation!==null')
        page.evaluate("window.dispatchEvent(new Event('pagehide'))")
        assert page.evaluate('commentAnimation===null')
        page.evaluate("window.dispatchEvent(new Event('pageshow'))")
        page.wait_for_function('() => commentAnimation!==null')
        page.emulate_media(reduced_motion='reduce')
        page.wait_for_function('() => commentAnimation===null')
        assert comment.evaluate('el=>getComputedStyle(el).transform')=='none'
        expect(comment).to_be_visible()
        page.emulate_media(reduced_motion='no-preference')
        page.wait_for_function('() => commentAnimation!==null')
        page.evaluate("state.items=[{key:'new',text:'actual notification',postTime:1}];refreshNotifications()")
        expect(comment).to_have_count(0)
        expect(page.locator('#notification-preview')).to_have_text('●actual notification')
        assert page.evaluate('commentAnimation===null')
        page.evaluate('state.items=[];refreshNotifications()')
        expect(comment).to_have_count(1)
        page.wait_for_function('() => commentAnimation!==null')
        for field,message in [('access','未許可'),('connected','接続していません')]:
            page.evaluate('(field)=>{state[field]=false;refreshNotifications()}',field)
            expect(comment).to_have_count(0)
            expect(page.locator('#notification-preview')).to_contain_text(message)
            assert page.evaluate('commentAnimation===null')
            page.evaluate('(field)=>{state[field]=true;refreshNotifications()}',field)
        assert page.locator('#notifications-action-help').count()==0
        assert '×：Androidから削除' not in page.content()
        expect(page.locator('#notification-permission')).to_contain_text('通知は端末内のメモリだけで扱い')
        page.locator('#notification-preview').click()
        expect(page.locator('#notifications')).to_have_class('screen active')
        assert not errors, errors
        browser.close()
        print('PASS eight exact comments, no repeats, 8s animation, clipping, reduced motion, screen/background lifecycle, notification/access transitions, help removal')
finally:
    server.shutdown();server.server_close()
