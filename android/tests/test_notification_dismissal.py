"""One-notification deletion UI tests. Android cancelNotification is not executed here."""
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
        page = browser.new_page(viewport={'width':384,'height':824})
        errors=[]
        page.on('pageerror', lambda error: errors.append(str(error)))
        page.add_init_script('''
          window.calls=[];
          window.state={access:true,connected:true,items:[
            {key:'old',appName:'Old',text:'older notification',postTime:1,clearable:true},
            {key:'new/"<key>',appName:'New',text:'newest notification',postTime:2,clearable:true}
          ]};
          window.ZardAndroid={
            getState:()=>JSON.stringify({volume:40,battery:60,lockEnabled:false}),
            getApps:()=>'[]',getDock:()=>'[]',getNotifications:()=>JSON.stringify(state),
            dismissNotification:key=>{
              calls.push(key);
              if(!state.access)return 'denied';
              const item=state.items.find(n=>n.key===key);
              if(!item)return 'stale';
              if(!item.clearable){state.items=state.items.filter(n=>n.key!==key);return 'hidden';}
              item.deleteState='pending';return 'requested';
            }
          };
        ''')
        page.goto(f'http://127.0.0.1:{server.server_port}/')
        page.emulate_media(reduced_motion='reduce')
        page.locator('#unlock').click();page.locator('#notification-preview').click()
        expect(page.locator('#notification-list li')).to_have_count(2)
        # Clicking content does not invoke deletion or an app launch.
        page.locator('#notification-list li').first.locator('p').click()
        assert page.evaluate('calls')==[]
        page.locator('#notification-list li').first.locator('button').click()
        assert page.evaluate('calls')==['new/"<key>']
        expect(page.locator('#notification-list li')).to_have_count(2)
        expect(page.locator('#notification-list li').first.locator('button')).to_be_disabled()
        expect(page.locator('#notifications-action-status')).to_contain_text('確認しています')
        expect(page.locator('#notification-preview')).to_contain_text('newest notification')
        # Only an observed OS removal removes a row and updates the preview.
        page.evaluate('state.items=state.items.filter(n=>n.key!==calls[0]);refreshNotifications()')
        expect(page.locator('#notification-list li')).to_have_count(1)
        expect(page.locator('#notification-preview')).to_contain_text('older notification')
        page.locator('#notification-list button').click()
        page.evaluate("state.items[0].deleteState='failed';refreshNotifications()")
        expect(page.locator('#notification-list li')).to_have_count(1)
        expect(page.locator('#notification-list button')).to_be_enabled()
        expect(page.locator('#notifications-action-status')).to_contain_text('確認できませんでした')
        for response in ['not_clearable','stale','failed','unavailable']:
            page.evaluate('(response)=>{ZardAndroid.dismissNotification=()=>response}',response)
            page.locator('#notification-list button').click()
            expect(page.locator('#notification-list li')).to_have_count(1)
            assert '完了' not in page.locator('#notifications-action-status').inner_text()
        page.evaluate("state.items[0].clearable=false;refreshNotifications()")
        expect(page.locator('#notification-list button')).to_be_enabled()
        expect(page.locator('#notification-list button')).to_have_attribute('aria-label', 'Zard OS内で非表示：Old')
        page.evaluate('state.access=false;refreshNotifications()')
        expect(page.locator('#notification-list li')).to_have_count(0)
        # An access revocation between render and click is rechecked by the bridge.
        page.evaluate("state.access=true;state.items[0].clearable=true;state.items[0].deleteState='';ZardAndroid.dismissNotification=()=>{state.access=false;return 'denied'};refreshNotifications()")
        page.locator('#notification-list button').click()
        expect(page.locator('#notification-list li')).to_have_count(0)
        expect(page.locator('#notifications-action-status')).to_contain_text('許可が必要')
        # Independent Android removal synchronizes to the empty state.
        page.evaluate('state.access=true;state.items=[];refreshNotifications()')
        expect(page.locator('#notification-list li')).to_have_count(0)
        expect(page.locator('#notification-preview .notification-empty-comment')).to_have_count(1)
        expect(page.locator('#notifications-clear')).to_be_disabled()
        page.evaluate("""() => {
          state={access:true,connected:true,items:[
            {key:'media',appName:'Music',text:'track',postTime:4,clearable:false},
            {key:'ok',appName:'Normal',text:'normal',postTime:3,clearable:true},
            {key:'fail',appName:'Failure',text:'remain',postTime:2,clearable:true}
          ]}; calls=[];
          ZardAndroid.dismissNotification=key=>{
            calls.push(key);
            const n=state.items.find(n=>n.key===key);
            if(!n)return 'stale';
            if(!n.clearable){state.items=state.items.filter(n=>n.key!==key);return 'hidden';}
            if(n.deleteState==='pending')return 'unavailable';
            n.deleteState='pending';return 'requested';
          }; refreshNotifications();
        }""")
        # Non-clearable action is enabled and only hides locally in the mock.
        page.locator('#notification-list li').first.locator('button').click()
        expect(page.locator('#notification-list li')).to_have_count(2)
        expect(page.locator('#notifications-action-status')).to_contain_text('Zard OS内だけ')
        expect(page.locator('#notification-preview')).to_contain_text('normal')
        assert page.evaluate('calls')==['media']
        page.evaluate("state.items.push({key:'media2',appName:'Music',text:'next',postTime:5,clearable:false});calls=[];refreshNotifications()")
        page.locator('#notifications-clear').click()
        assert page.evaluate('calls')==['media2','ok','fail']
        expect(page.locator('#notification-list li')).to_have_count(2)
        expect(page.locator('#notifications-clear')).to_be_disabled()
        # A synthetic repeated click cannot issue duplicate operations while pending.
        page.evaluate("document.querySelector('#notifications-clear').dispatchEvent(new Event('click'))")
        assert page.evaluate('calls')==['media2','ok','fail']
        page.evaluate("state.items=state.items.filter(n=>n.key!=='ok');state.items[0].deleteState='failed';refreshNotifications()")
        expect(page.locator('#notification-list li')).to_have_count(1)
        expect(page.locator('#notification-preview')).to_contain_text('remain')
        expect(page.locator('#notifications-status')).to_have_text('1件の通知')
        expect(page.locator('#notifications-clear')).to_be_enabled()
        expect(page.locator('#notifications-action-status')).to_contain_text('確認できませんでした')
        page.evaluate("state={access:true,connected:true,items:[{key:'only-media',appName:'Music',text:'playing',postTime:9,clearable:false}]};calls=[];refreshNotifications()")
        page.locator('#notifications-clear').click()
        assert page.evaluate('calls')==['only-media']
        expect(page.locator('#notifications-clear')).to_be_disabled()
        expect(page.locator('#notification-preview .notification-empty-comment')).to_have_count(1)
        expect(page.locator('#notifications-status')).to_have_text('今は通知はありません')
        # Reconnection may reset native in-memory hidden keys and restore active media.
        page.evaluate("state.connected=false;refreshNotifications()")
        expect(page.locator('#notifications-clear')).to_be_disabled()
        page.evaluate("state.connected=true;state.items=[{key:'only-media',appName:'Music',text:'playing',postTime:9,clearable:false}];refreshNotifications()")
        expect(page.locator('#notification-list li')).to_have_count(1)
        expect(page.locator('#notification-preview')).to_contain_text('playing')
        assert not errors, errors
        browser.close()
        print('PASS exact-key deletion, local hiding, mixed/hidden-only bulk, failure retention, pending lockout, counts/preview, access/reconnection and Android-event UI synchronization')
finally:
    server.shutdown();server.server_close()
