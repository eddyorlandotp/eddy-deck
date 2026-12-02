import copy, http.client, json, tempfile, time, unittest
from pathlib import Path
from unittest import mock
from companion.core import APIError, Deck
from companion import web
from companion.web import WebAccess, start_web

ROOT=Path(__file__).resolve().parents[1]
APP={'id':'browser-one','name':'Navegador de prueba','kind':'manual','target':r'C:\example\browser.exe','browser':True,'available':True,'category':'Navegadores','symbol':'browser'}
GOOD='una-clave-larga-1'
OTHER='otra-clave-larga-2'

class FakeWindows:
    def __init__(self):self.calls=[]
    def scan(self,root):return [copy.deepcopy(APP)],[]
    def launch(self,app,url):self.calls.append(('launch',app['id'],url));return {'status':'submitted','message':'Prueba'}
    def media_snapshot(self,apps):return {'aimp':False,'state':'unknown'}
    def media(self,*args):self.calls.append(('media',args));return {'status':'submitted'}
    def power(self,action):self.calls.append(('power',action))

class Base(unittest.TestCase):
    def setUp(self):
        self.scrypt=WebAccess.scrypt_n;WebAccess.scrypt_n=2**10
        self.tmp=tempfile.TemporaryDirectory();self.fake=FakeWindows()
        self.deck=Deck(Path(self.tmp.name),ROOT,adapter=self.fake,dry_run=True);self.deck.apps=[copy.deepcopy(APP)]
    def tearDown(self):
        self.deck.close();self.tmp.cleanup();WebAccess.scrypt_n=self.scrypt

class AccessTests(Base):
    def setUp(self):
        super().setUp();self.access=WebAccess(self.deck)
        self.owner=self.access.create_user('eddy','Eddy',GOOD,'owner')
    def test_password_is_never_stored_and_login_returns_a_session(self):
        token,user=self.access.login('Eddy ',GOOD,'1.1.1.1')
        self.assertEqual(user['name'],'eddy');self.assertEqual(self.access.session(token)['id'],self.owner['id'])
        text=(Path(self.tmp.name)/'web-access.json').read_text(encoding='utf-8')
        self.assertNotIn(GOOD,text);self.assertNotIn(token,text)
    def test_wrong_password_and_unknown_user_give_the_same_answer(self):
        with self.assertRaises(APIError) as wrong:self.access.login('eddy','mala-clave-larga','1.1.1.1')
        with self.assertRaises(APIError) as unknown:self.access.login('nadie',GOOD,'1.1.1.1')
        self.assertEqual((wrong.exception.status,str(wrong.exception)),(unknown.exception.status,str(unknown.exception)))
    def test_five_failures_lock_that_visitor_for_that_name(self):
        for _ in range(5):
            with self.assertRaises(APIError):self.access.login('eddy','mala-clave-larga','2.2.2.2')
        with self.assertRaises(APIError) as error:self.access.login('eddy',GOOD,'2.2.2.2')
        self.assertEqual(error.exception.status,429)
    def test_spreading_guesses_over_many_addresses_hits_the_account_limit(self):
        for i in range(20):
            with self.assertRaises(APIError) as error:self.access.login('eddy','mala-clave-larga',f'2.2.{i}.1')
            self.assertEqual(error.exception.status,401)
        with self.assertRaises(APIError) as error:self.access.login('eddy',GOOD,'3.3.3.3')
        self.assertEqual(error.exception.status,429)
    def test_strangers_cannot_lock_the_owner_out_of_a_known_device(self):
        device=self.access.trust(self.owner['id'])
        for i in range(25):
            with self.assertRaises(APIError):self.access.login('eddy','mala-clave-larga',f'2.2.{i}.1')
        self.assertTrue(self.access.login('eddy',GOOD,'3.3.3.3',device)[0])
        with self.assertRaises(APIError) as error:self.access.login('eddy',GOOD,'3.3.3.4','no-es-un-dispositivo')
        self.assertEqual(error.exception.status,429)
    def test_known_device_is_still_limited_per_visitor(self):
        device=self.access.trust(self.owner['id'])
        for _ in range(5):
            with self.assertRaises(APIError):self.access.login('eddy','mala-clave-larga','2.2.2.2',device)
        with self.assertRaises(APIError) as error:self.access.login('eddy',GOOD,'2.2.2.2',device)
        self.assertEqual(error.exception.status,429)
    def test_device_of_one_account_does_not_help_on_another(self):
        other=self.access.create_user('ana','Ana',OTHER,'guest')
        self.assertFalse(self.access.known('eddy',self.access.trust(other['id'])))
    def test_ipv6_addresses_in_one_64_count_as_one_visitor(self):
        for i in range(10):
            with self.assertRaises(APIError):self.access.login(f'user{i}','mala-clave-larga',f'2001:db8:1:2::{i+1:x}')
        with self.assertRaises(APIError) as error:self.access.login('eddy',GOOD,'2001:db8:1:2:ffff::9')
        self.assertEqual(error.exception.status,429)
        self.assertTrue(self.access.login('eddy',GOOD,'2001:db8:1:3::1')[0])
    def test_a_flood_against_made_up_names_cannot_empty_the_account_counter(self):
        for i in range(20):
            with self.assertRaises(APIError):self.access.login('eddy','mala-clave-larga',f'2.2.{i}.1')
        for i in range(6000):self.access.failed(f'10.{i//250}.{i%250}.7',f'inventado{i}')
        self.assertEqual(self.access.by_account.keys(),{'eddy'})
        with self.assertRaises(APIError) as error:self.access.login('eddy',GOOD,'3.3.3.3')
        self.assertEqual(error.exception.status,429)
    def test_a_full_visitor_table_blocks_nobody_and_forgets_nothing(self):
        self.access.tracked=5
        for i in range(5):self.access.failed(f'7.7.7.{i}','inventado')
        # Con la tabla llena, quien llega de nuevo todavía puede entrar con su contraseña...
        self.assertTrue(self.access.login('eddy',GOOD,'9.9.9.9')[0])
        # ...sus fallos ya no se anotan por visitante, pero sí en la cuenta...
        for i in range(20):
            with self.assertRaises(APIError) as error:self.access.login('eddy','mala-clave-larga',f'8.8.{i}.8')
            self.assertEqual(error.exception.status,401)
        self.assertEqual(set(self.access.by_visitor),{f'7.7.7.{i}' for i in range(5)})
        # ...así que el límite por cuenta sigue cerrando el paso a quien adivina.
        with self.assertRaises(APIError) as error:self.access.login('eddy',GOOD,'9.9.9.9')
        self.assertEqual(error.exception.status,429)
        # Y quienes ya estaban anotados siguen limitados.
        for _ in range(4):self.access.failed('7.7.7.0','inventado')
        with self.assertRaises(APIError) as error:self.access.login('inventado',GOOD,'7.7.7.0')
        self.assertEqual(error.exception.status,429)
    def test_old_failures_stop_counting_and_are_forgotten(self):
        for i in range(20):self.access.failed(f'2.2.{i}.1','eddy')
        with mock.patch('companion.web.time.monotonic',return_value=time.monotonic()+web.WINDOW+1):
            self.assertTrue(self.access.login('eddy',GOOD,'3.3.3.3')[0])
            self.access.forget_old(time.monotonic())
            self.assertEqual((self.access.by_visitor,self.access.by_pair,self.access.by_account),({},{},{}))
    def test_changing_a_password_forgets_known_devices(self):
        device=self.access.trust(self.owner['id'])
        self.access.change_password(self.owner['id'],GOOD,OTHER,'1.1.1.1')
        self.assertFalse(self.access.known('eddy',device))
    def test_resetting_a_password_on_the_pc_forgets_known_devices(self):
        device=self.access.trust(self.owner['id'])
        self.access.set_password('eddy',OTHER)
        self.assertFalse(self.access.known('eddy',device))
    def test_ten_failures_from_one_address_lock_that_address(self):
        for i in range(10):
            with self.assertRaises(APIError):self.access.login(f'user{i}','mala-clave-larga','4.4.4.4')
        with self.assertRaises(APIError) as error:self.access.login('eddy',GOOD,'4.4.4.4')
        self.assertEqual(error.exception.status,429)
        self.assertTrue(self.access.login('eddy',GOOD,'5.5.5.5')[0])
    def test_weak_password_and_bad_names_are_rejected(self):
        for name,password in (('ana','corta'),('A B',GOOD),('x',GOOD),('../etc',GOOD)):
            with self.subTest(name=name),self.assertRaises(ValueError):self.access.create_user(name,'Ana',password)
        with self.assertRaises(APIError):self.access.create_user('eddy','Otro',GOOD)
    def test_session_expires_and_logout_ends_it(self):
        token,_=self.access.login('eddy',GOOD,'1.1.1.1')
        self.access.logout(token);self.assertIsNone(self.access.session(token))
        token,_=self.access.login('eddy',GOOD,'1.1.1.1')
        self.access.find(self.owner['id'])['sessions'][-1]['expires']=int(time.time())-1
        self.assertIsNone(self.access.session(token))
    def test_invitation_is_single_use_and_guest_can_be_removed(self):
        invite=self.access.invite(self.owner['id'],'Pareja')
        self.assertNotIn(invite['code'],(Path(self.tmp.name)/'web-access.json').read_text(encoding='utf-8'))
        token,guest=self.access.accept(invite['code'],'pareja',OTHER,'6.6.6.6')
        self.assertEqual((guest['role'],guest['power']),('guest',False))
        with self.assertRaises(APIError):self.access.accept(invite['code'],'otra',OTHER,'6.6.6.6')
        self.assertTrue(any(d['id']==guest['id'] and d.get('web') for d in self.deck.devices))
        self.access.remove_user(self.owner['id'],guest['id'])
        self.assertIsNone(self.access.session(token))
        self.assertFalse(any(d['id']==guest['id'] for d in self.deck.devices))
        with self.assertRaises(APIError):self.access.login('pareja',OTHER,'6.6.6.6')
    def test_same_invitation_used_at_once_creates_only_one_person(self):
        import threading
        WebAccess.scrypt_n=2**14   # hace más lenta la creación para que las dos solicitudes se crucen
        invite=self.access.invite(self.owner['id'],'Pareja');results=[];gate=threading.Barrier(2)
        def use(name):
            gate.wait()
            try:self.access.accept(invite['code'],name,OTHER,'6.6.6.6');results.append('ok')
            except APIError as error:results.append(error.status)
        threads=[threading.Thread(target=use,args=(name,)) for name in ('uno','dos')]
        for thread in threads:thread.start()
        for thread in threads:thread.join()
        self.assertEqual(sorted(map(str,results)),['401','ok'])
        self.assertEqual(len(self.access.store['users']),2);self.assertEqual(self.access.store['invites'],[])
    def test_invitation_survives_a_rejected_name_or_password(self):
        invite=self.access.invite(self.owner['id'],'Pareja')
        with self.assertRaises(APIError):self.access.accept(invite['code'],'eddy',OTHER,'6.6.6.6')
        with self.assertRaises(ValueError):self.access.accept(invite['code'],'pareja','corta','6.6.6.6')
        self.assertEqual(self.access.accept(invite['code'],'pareja',OTHER,'6.6.6.6')[1]['name'],'pareja')
    def test_cancelled_invitation_never_comes_back(self):
        invite=self.access.invite(self.owner['id'],'Pareja')
        with self.assertRaises(APIError):self.access.accept(invite['code'],'eddy',OTHER,'6.6.6.6')
        self.access.cancel_invite(self.owner['id'],invite['id'])
        with self.assertRaises(APIError) as error:self.access.accept(invite['code'],'pareja',OTHER,'6.6.6.6')
        self.assertEqual(error.exception.status,401);self.assertEqual(self.access.store['invites'],[])
    def test_expired_invitation_is_refused(self):
        invite=self.access.invite(self.owner['id'],'Pareja')
        self.access.store['invites'][0]['expires']=int(time.time())-1
        with self.assertRaises(APIError):self.access.accept(invite['code'],'pareja',OTHER,'6.6.6.6')
    def test_guest_cannot_invite_remove_or_list_people(self):
        _,guest=self.access.accept(self.access.invite(self.owner['id'],'Pareja')['code'],'pareja',OTHER,'6.6.6.6')
        with self.assertRaises(APIError):self.access.invite(guest['id'],'Alguien')
        with self.assertRaises(APIError):self.access.remove_user(guest['id'],self.owner['id'])
        self.assertEqual(self.access.listing(guest)['users'],[])
        with self.assertRaises(APIError):self.access.remove_user(self.owner['id'],self.owner['id'])
    def test_revoking_the_device_on_the_pc_cuts_web_access(self):
        token,_=self.access.login('eddy',GOOD,'1.1.1.1')
        self.deck.dispatch('/api/devices/revoke',{'requestId':str(time.time_ns()),'id':self.owner['id']},'local')
        self.assertIsNone(self.access.session(token))
        with self.assertRaises(APIError):self.access.login('eddy',GOOD,'1.1.1.1')
    def test_changing_password_closes_other_sessions(self):
        old,_=self.access.login('eddy',GOOD,'1.1.1.1')
        with self.assertRaises(APIError):self.access.change_password(self.owner['id'],'mala-clave-larga',OTHER,'1.1.1.1')
        new=self.access.change_password(self.owner['id'],GOOD,OTHER,'1.1.1.1')
        self.assertIsNone(self.access.session(old));self.assertTrue(self.access.session(new))
        with self.assertRaises(APIError):self.access.login('eddy',GOOD,'7.7.7.7')
    def test_web_device_secret_cannot_be_used_as_a_phone_token(self):
        for candidate in (GOOD,self.owner['id'],''):
            with self.assertRaises(APIError):self.deck.authenticate(candidate)
    def test_users_survive_a_restart(self):
        again=WebAccess(self.deck)
        self.assertTrue(again.login('eddy',GOOD,'1.1.1.1')[0])

class HttpTests(Base):
    def setUp(self):
        super().setUp()
        self.access,self.server=start_web(self.deck,port=0,local_test=True)
        self.port=self.server.server_port;self.origin=f'http://127.0.0.1:{self.port}'
        self.owner=self.access.create_user('eddy','Eddy',GOOD,'owner')
    def request(self,method,path,body=None,cookie='',headers=None):
        connection=http.client.HTTPConnection('127.0.0.1',self.port,timeout=10)
        send={'Origin':self.origin} if method=='POST' else {}
        if body is not None:send['Content-Type']='application/json'
        if cookie:send['Cookie']=cookie
        send.update(headers or {})
        connection.request(method,path,json.dumps(body) if body is not None else None,send)
        response=connection.getresponse();raw=response.read();connection.close()
        return response,raw
    def login(self,name='eddy',password=GOOD):
        response,_=self.request('POST','/web/login',{'name':name,'password':password})
        self.assertEqual(response.status,200)
        return response.getheader('Set-Cookie').split(';')[0]
    def test_pages_and_api_need_a_session(self):
        response,_=self.request('GET','/')
        self.assertEqual((response.status,response.getheader('Location')),(302,'/login'))
        for path in ('/api/state','/app.js','/web/me','/web/users'):
            with self.subTest(path=path):self.assertEqual(self.request('GET',path)[0].status,401)
        self.assertEqual(self.request('POST','/api/launch',{'requestId':'a','appId':APP['id']})[0].status,401)
        self.assertEqual(self.fake.calls,[])
        self.assertEqual(self.request('GET','/login')[0].status,200)
        response,raw=self.request('GET','/apple-touch-icon.png')
        self.assertEqual((response.status,response.getheader('Content-Type'),raw[:4]),(200,'image/png',b'\x89PNG'))
    def test_login_sets_an_http_only_cookie_and_opens_the_panel(self):
        response,_=self.request('POST','/web/login',{'name':'eddy','password':GOOD})
        header=response.getheader('Set-Cookie')
        self.assertIn('HttpOnly',header);self.assertIn('SameSite=Lax',header);self.assertIn('Path=/',header)
        cookie=header.split(';')[0]
        response,raw=self.request('GET','/',cookie=cookie)
        self.assertEqual(response.status,200);self.assertIn(b'<script src="web.js" defer></script><script src="app.js" defer></script>',raw)
        response,raw=self.request('GET','/api/state',cookie=cookie)
        self.assertEqual(response.status,200);state=json.loads(raw)
        self.assertEqual(state['version'],web.VERSION)
        self.assertEqual((state['devices'],state['addresses'],state['internet']['addresses']),([],[],[]))
    def test_login_leaves_a_device_cookie_once_and_logout_keeps_it(self):
        connection=http.client.HTTPConnection('127.0.0.1',self.port,timeout=10)
        connection.request('POST','/web/login',json.dumps({'name':'eddy','password':GOOD}),{'Content-Type':'application/json','Origin':self.origin})
        response=connection.getresponse();response.read();cookies=response.msg.get_all('Set-Cookie');connection.close()
        self.assertEqual(len(cookies),2)
        device=next(c for c in cookies if c.startswith('eddydeck-test-device='))
        self.assertIn('HttpOnly',device);self.assertIn('Max-Age=31536000',device)
        both='; '.join(c.split(';')[0] for c in cookies)
        self.assertTrue(self.access.known('eddy',device.split(';')[0].split('=',1)[1]))
        response,_=self.request('GET','/web/me',cookie=both)
        self.assertEqual(response.status,200);self.assertIsNone(response.getheader('Set-Cookie'))
        response,_=self.request('POST','/web/logout',{},cookie=both)
        self.assertNotIn('device',response.getheader('Set-Cookie'))
    def test_a_session_alone_never_earns_a_device_cookie(self):
        response,_=self.request('GET','/web/me',cookie=self.login())
        self.assertEqual(response.status,200);self.assertIsNone(response.getheader('Set-Cookie'))
    def test_changing_password_over_http_replaces_the_device_cookie(self):
        connection=http.client.HTTPConnection('127.0.0.1',self.port,timeout=10)
        connection.request('POST','/web/login',json.dumps({'name':'eddy','password':GOOD}),{'Content-Type':'application/json','Origin':self.origin})
        response=connection.getresponse();response.read();first=response.msg.get_all('Set-Cookie');connection.close()
        old=next(c for c in first if 'device=' in c).split(';')[0].split('=',1)[1]
        connection=http.client.HTTPConnection('127.0.0.1',self.port,timeout=10)
        connection.request('POST','/web/password',json.dumps({'current':GOOD,'new':OTHER}),{'Content-Type':'application/json','Origin':self.origin,'Cookie':'; '.join(c.split(';')[0] for c in first)})
        response=connection.getresponse();response.read();second=response.msg.get_all('Set-Cookie');connection.close()
        self.assertEqual(response.status,200)
        new=next(c for c in second if 'device=' in c).split(';')[0].split('=',1)[1]
        self.assertFalse(self.access.known('eddy',old));self.assertTrue(self.access.known('eddy',new))
    def test_production_cookie_is_host_bound_and_secure(self):
        self.access.local_test=False;self.access.store['host']='deck.example.com'
        response,_=self.request('POST','/web/login',{'name':'eddy','password':GOOD},headers={'Host':'deck.example.com','Origin':'https://deck.example.com'})
        header=response.getheader('Set-Cookie')
        self.assertTrue(header.startswith('__Host-eddydeck='));self.assertIn('Secure',header)
    def test_unencrypted_visits_are_redirected_and_cannot_log_in(self):
        self.access.local_test=False;self.access.store['host']='deck.example.com'
        site={'Host':'deck.example.com','X-Forwarded-Proto':'http'}
        response,_=self.request('GET','/login?x=1',headers=site)
        self.assertEqual((response.status,response.getheader('Location')),(308,'https://deck.example.com/login?x=1'))
        response,_=self.request('POST','/web/login',{'name':'eddy','password':GOOD},headers={**site,'Origin':'https://deck.example.com'})
        self.assertEqual(response.status,403);self.assertIsNone(response.getheader('Set-Cookie'))
        self.assertEqual(self.request('GET','/login',headers={'Host':'deck.example.com','X-Forwarded-Proto':'https'})[0].status,200)
    def test_wrong_host_or_origin_is_refused(self):
        self.assertEqual(self.request('GET','/login',headers={'Host':'evil.example'})[0].status,403)
        response,_=self.request('POST','/web/login',{'name':'eddy','password':GOOD},headers={'Origin':'https://evil.example'})
        self.assertEqual(response.status,403)
        connection=http.client.HTTPConnection('127.0.0.1',self.port,timeout=10)
        connection.request('POST','/web/login',json.dumps({'name':'eddy','password':GOOD}),{'Content-Type':'application/json'})
        self.assertEqual(connection.getresponse().status,403);connection.close()
    def test_forms_cannot_post(self):
        connection=http.client.HTTPConnection('127.0.0.1',self.port,timeout=10)
        connection.request('POST','/web/login','name=eddy&password='+GOOD,{'Content-Type':'application/x-www-form-urlencoded','Origin':self.origin})
        self.assertEqual(connection.getresponse().status,415);connection.close()
    def test_logged_in_action_runs_as_that_person(self):
        cookie=self.login()
        response,raw=self.request('POST','/api/launch',{'requestId':'launch-1','appId':APP['id']},cookie=cookie)
        self.assertEqual(response.status,200,raw)
        self.assertIn(self.owner['id'],self.deck.sessions)
    def test_guest_without_power_cannot_use_power_terminate_or_import(self):
        invite=self.access.invite(self.owner['id'],'Pareja')
        response,_=self.request('POST','/web/invites/accept',{'code':invite['code'],'name':'pareja','password':OTHER})
        self.assertEqual(response.status,200);cookie=response.getheader('Set-Cookie').split(';')[0]
        for path in ('/api/power/prepare','/api/power/confirm','/api/windows/terminate/prepare','/api/backup/import','/api/repair','/web/invites/create','/web/users/remove'):
            with self.subTest(path=path):
                self.assertEqual(self.request('POST',path,{'requestId':path,'action':'shutdown','id':self.owner['id'],'display':'X'},cookie=cookie)[0].status,403)
        self.assertEqual(self.request('POST','/api/power/cancel',{'requestId':'c'},cookie=cookie)[0].status,200)
        self.assertEqual(self.fake.calls,[])
    def test_pairing_is_not_offered_on_the_web_listener(self):
        pin=self.deck.renew_pin()
        self.assertEqual(self.request('POST','/auth/pair',{'pin':pin,'name':'Intruso'})[0].status,401)
        self.assertEqual(self.request('POST','/auth/pair',{'pin':pin,'name':'Intruso'},cookie=self.login())[0].status,404)
        self.assertEqual(len(self.deck.devices),1)
    def test_logout_and_removed_person_lose_the_panel(self):
        cookie=self.login()
        response,_=self.request('POST','/web/logout',{},cookie=cookie)
        self.assertEqual(response.status,200);self.assertIn('Max-Age=0',response.getheader('Set-Cookie'))
        self.assertEqual(self.request('GET','/api/state',cookie=cookie)[0].status,401)
        other=self.login()
        self.access.remove_by_name('eddy')
        self.assertEqual(self.request('GET','/api/state',cookie=other)[0].status,401)
    def test_login_is_throttled_over_http_by_visitor_address(self):
        for i in range(10):
            self.assertEqual(self.request('POST','/web/login',{'name':f'user{i}','password':'mala-clave-larga'},headers={'CF-Connecting-IP':'9.9.9.9'})[0].status,401)
        self.assertEqual(self.request('POST','/web/login',{'name':'eddy','password':GOOD},headers={'CF-Connecting-IP':'9.9.9.9'})[0].status,429)
        self.assertEqual(self.request('POST','/web/login',{'name':'eddy','password':GOOD},headers={'CF-Connecting-IP':'8.8.4.4'})[0].status,200)

class StartupTests(Base):
    def test_web_user_created_before_first_start_does_not_block_the_certificate(self):
        from companion.core import ensure_certificate
        WebAccess(self.deck).create_user('eddy','Eddy',GOOD,'owner')
        self.assertEqual(len(ensure_certificate(Path(self.tmp.name))[2]),64)
    def test_missing_certificate_with_a_paired_phone_is_still_refused(self):
        from companion.core import ensure_certificate
        pin=self.deck.renew_pin();self.deck.pair({'pin':pin,'name':'Celular'},'127.0.0.1')
        with self.assertRaises(RuntimeError):ensure_certificate(Path(self.tmp.name))
    def test_web_listener_stays_off_until_prepared_on_the_pc(self):
        self.assertIsNone(web.start_if_enabled(self.deck))
        access=WebAccess(self.deck);access.create_user('eddy','Eddy',GOOD,'owner')
        self.assertIsNone(web.start_if_enabled(self.deck))
        access.store['host']='deck.example.com';access.store['enabled']=True;access.save()
        self.assertEqual(len(self.deck.servers),0)
        started=web.start_if_enabled(self.deck,port=0)
        self.assertEqual(started.host,'deck.example.com');self.assertEqual(len(self.deck.servers),1)
        self.assertEqual(self.deck.servers[0].server_address[0],'127.0.0.1')

if __name__=='__main__':unittest.main()
