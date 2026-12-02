"""Acceso web con usuarios propios, pensado para publicarse detrás de un túnel.

El listener solo escucha en 127.0.0.1: quien lo alcanza es el túnel, nunca la red.
Cada persona tiene su usuario y contraseña. Cada usuario es además un
"dispositivo" del receptor, de modo que los límites por dispositivo, la
cancelación de tareas y la revocación desde la PC funcionan igual que con un
celular vinculado.
"""
from __future__ import annotations
import collections, datetime as dt, hashlib, hmac, ipaddress, json, re, secrets, socket, threading, time, uuid
from http.cookies import CookieError, SimpleCookie
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from companion.core import APIError, Handler, LOG, Server, VERSION, atomic_json, clean_text, read_json

WEB_PORT=47992
SESSION_SECONDS=30*24*3600
DEVICE_SECONDS=365*24*3600
WINDOW=900            # segundos durante los que cuenta un intento fallido
VISITOR_FAILURES=10   # por visitante
PAIR_FAILURES=5       # por visitante y usuario
INVITE_SECONDS=24*3600
MAX_USERS=8
MAX_INVITES=5
USER_NAME=re.compile(r'[a-z0-9][a-z0-9._-]{2,31}')
HOST_NAME=re.compile(r'(?=.{4,253}$)([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}')
# Rutas que un acceso sin permiso de energía no puede usar (cancelar siempre se permite).
POWER_PATHS=('/api/power/','/api/windows/terminate/')
# Rutas reservadas a quien administra los accesos.
OWNER_PATHS=('/api/backup/import','/api/installation/repair','/api/repair')
PUBLIC_FILES={'/login':'login.html','/invite':'login.html','/login.js':'login.js','/web.css':'web.css','/styles.css':'styles.css','/icon.svg':'icon.svg','/manifest.webmanifest':'manifest.webmanifest',
              '/apple-touch-icon.png':'apple-touch-icon.png','/icon-192.png':'icon-192.png','/icon-512.png':'icon-512.png'}
PRIVATE_FILES={'/':'index.html','/index.html':'index.html','/accesos':'accesos.html','/accesos.js':'accesos.js','/web.js':'web.js','/audio.js':'audio.js','/app.js':'app.js','/extended.js':'extended.js','/beta2.js':'beta2.js','/pickers.js':'pickers.js','/manual.js':'manual.js'}
MIME={'.html':'text/html; charset=utf-8','.js':'text/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.svg':'image/svg+xml','.png':'image/png','.webmanifest':'application/manifest+json; charset=utf-8'}
INDEX_HEAD=b'<link rel="manifest" href="manifest.webmanifest"><link rel="apple-touch-icon" href="apple-touch-icon.png"><meta name="apple-mobile-web-app-capable" content="yes"><meta name="mobile-web-app-capable" content="yes"><meta name="apple-mobile-web-app-title" content="Eddy Deck"><link rel="stylesheet" href="web.css">'
INDEX_SCRIPT=b'<script src="app.js" defer></script>'

def clean_user_name(value):
    name=value.strip().lower() if isinstance(value,str) else ''
    if not USER_NAME.fullmatch(name):
        raise ValueError('El usuario lleva de 3 a 32 caracteres: letras minúsculas, números, punto o guion.')
    return name

def check_password(value):
    if not isinstance(value,str) or not 10<=len(value)<=128:
        raise ValueError('La contraseña debe tener entre 10 y 128 caracteres.')
    return value

def clean_host(value):
    host=value.strip().lower() if isinstance(value,str) else ''
    if not HOST_NAME.fullmatch(host):
        raise ValueError('Escribe solo el nombre del sitio, por ejemplo deck.ejemplo.com.')
    return host

class WebAccess:
    """Usuarios, contraseñas, sesiones e invitaciones del acceso web."""
    scrypt_n=2**15
    account_failures=20   # fallos por cuenta desde dispositivos desconocidos, en 15 minutos
    tracked=20000         # visitantes con fallos recientes que se recuerdan a la vez

    def __init__(self,deck,local_test=False):
        self.deck=deck; self.path=Path(deck.data)/'web-access.json'; self.local_test=local_test
        self.lock=threading.RLock()
        self.store=read_json(self.path,{'version':1,'enabled':False,'host':'','users':[],'invites':[]})
        for key,default in (('enabled',False),('host',''),('users',[]),('invites',[])):
            self.store.setdefault(key,default)
        # Contadores de fallos recientes, separados por visitante, por visitante y usuario, y por cuenta.
        self.by_visitor={};self.by_pair={};self.by_account={}
        self.hashing=threading.BoundedSemaphore(3)
        self.dummy_salt=secrets.token_bytes(16)

    # ------------------------------------------------------------ utilidades
    @property
    def host(self):return self.store['host']

    def save(self):atomic_json(self.path,self.store)

    @staticmethod
    def digest(token):return hashlib.sha256(token.encode('utf-8')).hexdigest()

    def password_hash(self,password,salt):
        # scrypt usa ~32 MiB por cálculo: se limita cuántos corren a la vez.
        if not self.hashing.acquire(timeout=5):raise APIError(429,'Hay demasiadas solicitudes. Intenta de nuevo en un momento.')
        try:return hashlib.scrypt(password.encode('utf-8'),salt=salt,n=self.scrypt_n,r=8,p=1,maxmem=2**27,dklen=32).hex()
        finally:self.hashing.release()

    def find(self,user_id):
        return next((u for u in self.store['users'] if u['id']==user_id),None)

    def device_active(self,user):
        # Revocar el dispositivo desde el panel de la PC corta también el acceso web.
        return any(d['id']==user['id'] for d in self.deck.devices)

    def public(self,user):
        now=int(time.time())
        return {'id':user['id'],'name':user['name'],'display':user['display'],'role':user['role'],'power':bool(user['power']),
                'created':user['created'],'active':self.device_active(user),'sessions':sum(1 for s in user['sessions'] if s['expires']>now)}

    def add_device(self,user):
        with self.deck.lock:
            if len(self.deck.devices)>=20:raise APIError(409,'Hay 20 vínculos guardados. Revoca uno desde la PC antes de agregar otro acceso.')
            # El hash sale de un secreto que se descarta: este vínculo no sirve como token de celular.
            entry={'id':user['id'],'name':'Web · '+user['display'],'hash':self.digest(secrets.token_urlsafe(32)),'paired':user['created'],'web':True}
            updated=self.deck.devices+[entry]
            atomic_json(Path(self.deck.data)/'devices.json',updated);self.deck.devices=updated

    def drop_device(self,user_id):
        with self.deck.lock:
            updated=[d for d in self.deck.devices if d['id']!=user_id]
            if len(updated)!=len(self.deck.devices):
                atomic_json(Path(self.deck.data)/'devices.json',updated);self.deck.devices=updated
            self.deck.sessions.pop(user_id,None)

    @staticmethod
    def origin(ip):
        """Clave para contar intentos: una red IPv6 /64 completa cuenta como un solo visitante."""
        try:address=ipaddress.ip_address(ip)
        except ValueError:return str(ip)[:64]
        if address.version==6:
            mapped=address.ipv4_mapped
            return str(mapped) if mapped else str(ipaddress.ip_network((address,64),strict=False))
        return str(address)

    def throttle(self,ip,name='',known=False):
        """Tres límites en 15 minutos, todos decididos bajo el candado:
        - por visitante (10 fallos) y por visitante y usuario (5 fallos);
        - por cuenta (20 fallos desde dispositivos desconocidos, vengan de donde vengan), para que
          repartir los intentos entre muchas direcciones no permita adivinar la contraseña.
        El límite por cuenta no aplica a un dispositivo que ya entró antes con esa cuenta (known):
        así nadie puede dejar fuera a su dueño fallando a propósito con su nombre de usuario.
        """
        now=time.monotonic();key=self.origin(ip)
        recent=lambda marks:sum(1 for at in marks if at>now-WINDOW) if marks else 0
        with self.lock:
            if recent(self.by_visitor.get(key))>=VISITOR_FAILURES or (name and recent(self.by_pair.get((key,name)))>=PAIR_FAILURES):
                raise APIError(429,'Demasiados intentos. Espera 15 minutos.')
            if name and not known and recent(self.by_account.get(name))>=self.account_failures:
                raise APIError(429,'Demasiados intentos en esta cuenta. Espera 15 minutos o entra desde un dispositivo que ya hayas usado.')
            # Si ya no cabe registrar a un visitante nuevo, se le rechaza: nunca se descartan
            # fallos recientes para hacer sitio, porque eso permitiría vaciar los contadores.
            if not known and key not in self.by_visitor and len(self.by_visitor)>=self.tracked:
                self.forget_old(now)
                if len(self.by_visitor)>=self.tracked:raise APIError(429,'Hay demasiados intentos en curso. Espera unos minutos.')

    def forget_old(self,now):
        for counters in (self.by_visitor,self.by_pair,self.by_account):
            for key in [k for k,marks in counters.items() if not marks or marks[-1]<=now-WINDOW]:del counters[key]

    def failed(self,ip,name='',known=False):
        now=time.monotonic();key=self.origin(ip)
        with self.lock:
            if len(self.by_visitor)>=self.tracked or len(self.by_pair)>=self.tracked:self.forget_old(now)
            # Cada contador guarda solo los últimos fallos que necesita su límite y vive aparte:
            # una avalancha contra nombres inventados no toca el contador de una cuenta real.
            if key in self.by_visitor or len(self.by_visitor)<self.tracked:
                self.by_visitor.setdefault(key,collections.deque(maxlen=VISITOR_FAILURES)).append(now)
            if name and ((key,name) in self.by_pair or len(self.by_pair)<self.tracked):
                self.by_pair.setdefault((key,name),collections.deque(maxlen=PAIR_FAILURES)).append(now)
            if name and not known and any(u['name']==name for u in self.store['users']):
                self.by_account.setdefault(name,collections.deque(maxlen=self.account_failures)).append(now)

    # ------------------------------------------------------------ dispositivos conocidos
    def known(self,name,token):
        """True si este navegador ya entró antes con esa cuenta (cookie de dispositivo válida)."""
        if not token or not isinstance(token,str) or len(token)>128:return False
        digest=self.digest(token)
        with self.lock:
            user=next((u for u in self.store['users'] if u['name']==name),None)
            return bool(user) and any(hmac.compare_digest(digest,k['hash']) for k in user.get('known',[]))

    def trust(self,user_id):
        """Marca este navegador como conocido para esa cuenta; devuelve el valor de su cookie."""
        token=secrets.token_urlsafe(32)
        with self.lock:
            user=self.find(user_id)
            if not user:raise APIError(401,'Inicia sesión.')
            user['known']=user.get('known',[])[-9:]+[{'hash':self.digest(token),'created':int(time.time())}]
            self.save()
        return token

    def new_session(self,user_id):
        token=secrets.token_urlsafe(32);now=int(time.time())
        with self.lock:
            user=self.find(user_id)
            if not user:raise APIError(401,'Usuario o contraseña incorrectos.')
            live=[s for s in user['sessions'] if s['expires']>now][-4:]
            user['sessions']=live+[{'hash':self.digest(token),'created':now,'expires':now+SESSION_SECONDS}]
            self.save()
        return token

    # ------------------------------------------------------------ usuarios
    def create_user(self,name,display,password,role='guest',power=False):
        name=clean_user_name(name);check_password(password)
        display=clean_text(display or name,40)
        if role not in ('owner','guest'):raise ValueError('Tipo de acceso no válido.')
        salt=secrets.token_bytes(16);hashed=self.password_hash(password,salt)
        with self.lock:
            if any(u['name']==name for u in self.store['users']):raise APIError(409,'Ese usuario ya existe. Elige otro nombre.')
            if len(self.store['users'])>=MAX_USERS:raise APIError(409,f'Hay {MAX_USERS} accesos web. Quita uno antes de agregar otro.')
            user={'id':uuid.uuid4().hex,'name':name,'display':display,'role':role,'power':bool(power) or role=='owner',
                  'salt':salt.hex(),'hash':hashed,'created':dt.datetime.now(dt.timezone.utc).isoformat(),'sessions':[]}
            self.add_device(user)
            self.store['users'].append(user)
            try:self.save()
            except Exception:
                self.store['users'].remove(user);self.drop_device(user['id']);raise
            return self.public(user)

    def login(self,name,password,ip,device=''):
        name=name.strip().lower()[:64] if isinstance(name,str) else ''
        known=self.known(name,device)
        self.throttle(ip,name,known)
        with self.lock:
            user=self.find(next((u['id'] for u in self.store['users'] if u['name']==name),''))
            salt=bytes.fromhex(user['salt']) if user else self.dummy_salt
            expected=user['hash'] if user else ''
        # Se calcula siempre, exista o no el usuario, para no revelarlo por el tiempo de respuesta.
        attempt=self.password_hash(password if isinstance(password,str) and len(password)<=128 else '',salt)
        if not user or not hmac.compare_digest(attempt,expected) or not self.device_active(user):
            self.failed(ip,name,known);raise APIError(401,'Usuario o contraseña incorrectos.')
        token=self.new_session(user['id'])
        return token,self.public(user)

    def session(self,token):
        if not token or len(token)>128:return None
        digest=self.digest(token);now=int(time.time())
        with self.lock:
            for user in self.store['users']:
                for item in user['sessions']:
                    if item['expires']>now and hmac.compare_digest(digest,item['hash']):
                        return self.public(user) if self.device_active(user) else None
        return None

    def logout(self,token):
        if not token or len(token)>128:return
        digest=self.digest(token)
        with self.lock:
            for user in self.store['users']:
                kept=[s for s in user['sessions'] if not hmac.compare_digest(digest,s['hash'])]
                if len(kept)!=len(user['sessions']):user['sessions']=kept;self.save();return

    def change_password(self,user_id,current,new,ip):
        check_password(new)
        with self.lock:
            user=self.find(user_id)
            if not user:raise APIError(401,'Inicia sesión.')
            name=user['name'];salt=bytes.fromhex(user['salt']);expected=user['hash']
        # Quien llega aquí ya tiene una sesión válida: cuenta como dispositivo conocido.
        self.throttle(ip,name,True)
        if not hmac.compare_digest(self.password_hash(current if isinstance(current,str) and len(current)<=128 else '',salt),expected):
            self.failed(ip,name,True);raise APIError(401,'La contraseña actual no coincide.')
        new_salt=secrets.token_bytes(16);hashed=self.password_hash(new,new_salt)
        with self.lock:
            user=self.find(user_id)
            if not user:raise APIError(401,'Inicia sesión.')
            # Cambiar la contraseña cierra las demás sesiones abiertas de esa persona y olvida
            # sus dispositivos conocidos; el navegador que la cambió recibe una marca nueva.
            user['salt']=new_salt.hex();user['hash']=hashed;user['sessions']=[];user['known']=[];self.save()
        return self.new_session(user_id)

    def set_password(self,name,password):
        """Restablecer desde la PC, sin la contraseña anterior."""
        name=clean_user_name(name);check_password(password)
        salt=secrets.token_bytes(16);hashed=self.password_hash(password,salt)
        with self.lock:
            user=next((u for u in self.store['users'] if u['name']==name),None)
            if not user:raise ValueError('No existe ese usuario.')
            # También se olvidan sus dispositivos conocidos: se restablece cuando hay dudas.
            user['salt']=salt.hex();user['hash']=hashed;user['sessions']=[];user['known']=[];self.save()

    def remove_user(self,actor_id,target_id):
        with self.lock:
            actor=self.find(actor_id);target=self.find(target_id if isinstance(target_id,str) else '')
            if not actor or actor['role']!='owner':raise APIError(403,'Solo quien administra puede quitar accesos.')
            if not target:raise APIError(404,'Ese acceso ya no existe.')
            if target['id']==actor['id']:raise APIError(409,'No puedes quitar tu propio acceso desde la página. Hazlo desde la PC.')
            self.store['users'].remove(target);self.save()
            self.drop_device(target['id'])
        return {'status':'removed'}

    def remove_by_name(self,name):
        """Quitar desde la PC."""
        with self.lock:
            target=next((u for u in self.store['users'] if u['name']==name),None)
            if not target:raise ValueError('No existe ese usuario.')
            self.store['users'].remove(target);self.save();self.drop_device(target['id'])

    # ------------------------------------------------------------ invitaciones
    def invite(self,actor_id,display,power=False):
        display=clean_text(display,40)
        code=secrets.token_urlsafe(24);now=int(time.time())
        with self.lock:
            actor=self.find(actor_id)
            if not actor or actor['role']!='owner':raise APIError(403,'Solo quien administra puede invitar.')
            self.store['invites']=[i for i in self.store['invites'] if i['expires']>now]
            if len(self.store['invites'])>=MAX_INVITES:raise APIError(409,'Hay demasiadas invitaciones pendientes. Cancela una primero.')
            if len(self.store['users'])>=MAX_USERS:raise APIError(409,f'Hay {MAX_USERS} accesos web. Quita uno antes de invitar.')
            entry={'id':uuid.uuid4().hex,'hash':self.digest(code),'display':display,'power':bool(power),'expires':now+INVITE_SECONDS}
            self.store['invites'].append(entry);self.save()
        return {'id':entry['id'],'code':code,'display':display,'power':entry['power'],'expires':entry['expires']}

    def cancel_invite(self,actor_id,invite_id):
        with self.lock:
            actor=self.find(actor_id)
            if not actor or actor['role']!='owner':raise APIError(403,'Solo quien administra puede cancelar invitaciones.')
            self.store['invites']=[i for i in self.store['invites'] if i['id']!=invite_id];self.save()
        return {'status':'cancelled'}

    def accept(self,code,name,password,ip):
        self.throttle(ip)
        digest=self.digest(code) if isinstance(code,str) and len(code)<=128 else '';now=int(time.time())
        with self.lock:
            entry=next((i for i in self.store['invites'] if i['expires']>now and hmac.compare_digest(digest,i['hash'])),None)
        if not entry:
            self.failed(ip);raise APIError(401,'La invitación no es válida o ya venció. Pide otra.')
        # Lo que puede rechazarse por un dato mal escrito se revisa antes de gastar la invitación.
        name=clean_user_name(name);check_password(password)
        with self.lock:
            if any(u['name']==name for u in self.store['users']):raise APIError(409,'Ese usuario ya existe. Elige otro nombre.')
            if len(self.store['users'])>=MAX_USERS:raise APIError(409,f'Hay {MAX_USERS} accesos web. Pide que quiten uno.')
            # Una invitación sirve una sola vez: se retira aquí, bajo el candado, y solo si sigue en la
            # lista. Así dos solicitudes simultáneas no crean dos accesos, y una invitación que se
            # canceló mientras tanto no revive: nunca se vuelve a agregar.
            if entry not in self.store['invites']:raise APIError(401,'La invitación no es válida o ya venció. Pide otra.')
            self.store['invites'].remove(entry);self.save()
        user=self.create_user(name,entry['display'],password,'guest',entry['power'])
        return self.new_session(user['id']),user

    def listing(self,actor):
        if actor['role']!='owner':return {'me':actor,'users':[],'invites':[]}
        now=int(time.time())
        with self.lock:
            return {'me':actor,'users':[self.public(u) for u in self.store['users']],
                    'invites':[{'id':i['id'],'display':i['display'],'power':i['power'],'expires':i['expires']} for i in self.store['invites'] if i['expires']>now]}

class WebServer(Server):
    def __init__(self,address,deck,access):
        self.deck=deck;self.local=False;self.access=access;self.slots=threading.BoundedSemaphore(24)
        ThreadingHTTPServer.__init__(self,address,WebHandler)

class WebHandler(Handler):
    def respond(self,status,value,content_type='application/json; charset=utf-8',headers=()):
        body=value if isinstance(value,bytes) else json.dumps(value,ensure_ascii=False).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type',content_type)
        self.send_header('Content-Length',str(len(body)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Strict-Transport-Security','max-age=31536000')
        self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; manifest-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        for name,content in headers:self.send_header(name,content)
        self.end_headers();self.wfile.write(body)

    def guard(self):
        access=self.server.access;host=self.headers.get('Host','').lower()
        port=self.server.server_port
        if access.local_test and host in {f'127.0.0.1:{port}',f'localhost:{port}'}:scheme='http'
        elif access.host and host==access.host:scheme='https'
        else:raise APIError(403,'Host no permitido.')
        origin=self.headers.get('Origin')
        if origin and origin!=scheme+'://'+host:raise APIError(403,'Origen no permitido.')
        # Un formulario de otro sitio no puede enviar JSON con este origen: se exige en toda escritura.
        if self.command=='POST' and not origin:raise APIError(403,'Origen no permitido.')
        if not self.client_address[0].startswith('127.'):raise APIError(403,'Solo a través del túnel.')

    def plain(self):
        """True si quien visita llegó al túnel sin cifrar (http://)."""
        return not self.server.access.local_test and self.headers.get('X-Forwarded-Proto','https').strip().lower()!='https'

    def visitor(self):
        """Dirección de quien visita, según el túnel; sirve solo para limitar intentos."""
        try:return str(ipaddress.ip_address(self.headers.get('CF-Connecting-IP','').strip()))
        except ValueError:return self.client_address[0]

    def cookie_name(self):
        return 'eddydeck-test' if self.server.access.local_test else '__Host-eddydeck'

    def cookie(self,token,age,name=None):
        secure='' if self.server.access.local_test else ' Secure;'
        return ('Set-Cookie',f'{name or self.cookie_name()}={token}; Path=/;{secure} HttpOnly; SameSite=Lax; Max-Age={age}')

    def token(self,name=None):
        raw=self.headers.get('Cookie','')
        if not raw or len(raw)>4096:return ''
        try:morsel=SimpleCookie(raw).get(name or self.cookie_name())
        except CookieError:return ''
        return morsel.value if morsel else ''

    def device_name(self):
        return self.cookie_name()+'-device'

    def remember(self,user,headers):
        """Deja en este navegador la cookie de dispositivo conocido, si todavía no la tiene."""
        access=self.server.access
        if not access.known(user['name'],self.token(self.device_name())):
            headers.append(self.cookie(access.trust(user['id']),DEVICE_SECONDS,self.device_name()))
        return headers

    def user(self,required=True):
        user=self.server.access.session(self.token())
        if not user and required:raise APIError(401,'Inicia sesión.')
        return user

    def authenticate(self):
        user=self.user()
        self.server.deck.sessions[user['id']]={'name':'Web · '+user['display'],'via':'Página web','at':time.time()}
        return user['id']

    def allow(self,user,path):
        if path.startswith(OWNER_PATHS) and user['role']!='owner':
            raise APIError(403,'Esa acción está reservada a quien administra Eddy Deck.')
        if path.startswith(POWER_PATHS) and path!='/api/power/cancel' and not user['power']:
            raise APIError(403,'Tu acceso no incluye energía ni finalizar programas.')

    def file(self,filename,index=False):
        body=(self.server.deck.resources/'ui'/filename).read_bytes()
        if index:
            body=body.replace(b'</head>',INDEX_HEAD+b'</head>',1).replace(INDEX_SCRIPT,b'<script src="web.js" defer></script>'+INDEX_SCRIPT,1)
        self.respond(200,body,MIME[Path(filename).suffix])

    def do_GET(self):
        try:
            self.guard();path=urlsplit(self.path).path;access=self.server.access
            if self.plain():
                target=self.path if self.path.startswith('/') and not self.path.startswith('//') else '/'
                return self.respond(308,b'','text/plain; charset=utf-8',[('Location','https://'+access.host+target)])
            if path=='/health':return self.respond(200,{'ok':True})
            if path in PUBLIC_FILES:return self.file(PUBLIC_FILES[path])
            user=self.user(False)
            if not user:
                if path in ('/','/index.html','/accesos'):return self.respond(302,b'','text/plain; charset=utf-8',[('Location','/login')])
                raise APIError(401,'Inicia sesión.')
            if path=='/web/me':return self.respond(200,user)
            if path=='/web/users':return self.respond(200,access.listing(user))
            if path=='/api/heartbeat':
                self.authenticate();return self.respond(200,{'name':socket.gethostname(),'version':VERSION,'addresses':[]})
            if path in ('/api/state','/api/backup'):
                self.authenticate()
                if path.endswith('backup'):return self.respond(200,self.server.deck.export_profile())
                state=self.server.deck.state()
                # Por la web no se muestran los vínculos ni las direcciones de la red de casa:
                # los accesos se administran en /accesos y los celulares, desde la PC.
                state['devices']=[];state['addresses']=[];state['internet']={'addresses':[],'method':''}
                return self.respond(200,state)
            if path in PRIVATE_FILES:return self.file(PRIVATE_FILES[path],path in ('/','/index.html'))
            raise APIError(404,'No encontrado.')
        except APIError as exc:self.respond(exc.status,{'error':str(exc)})
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception:
            LOG.exception('Error leyendo el acceso web');self.respond(500,{'error':'No se pudo leer el estado.'})

    def do_POST(self):
        try:
            self.guard()
            if self.plain():raise APIError(403,'Usa https.')
            if self.headers.get('Transfer-Encoding'):raise APIError(400,'Formato no compatible.')
            if self.headers.get_content_type()!='application/json':raise APIError(415,'Usa JSON.')
            path=urlsplit(self.path).path;access=self.server.access
            limit=131072
            if path=='/api/backup/import':
                # Igual que en el receptor: se identifica a la persona antes de leer un cuerpo grande.
                self.allow(self.user(),path);limit=4*1024*1024
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=limit:raise APIError(413,'Solicitud demasiado grande o vacía.')
            body=json.loads(self.rfile.read(size))
            if not isinstance(body,dict):raise APIError(400,'Solicitud no válida.')
            if path=='/web/login':
                token,user=access.login(body.get('name'),body.get('password'),self.visitor(),self.token(self.device_name()))
                return self.respond(200,{'user':user},headers=self.remember(user,[self.cookie(token,SESSION_SECONDS)]))
            if path=='/web/invites/accept':
                token,user=access.accept(body.get('code'),body.get('name'),body.get('password'),self.visitor())
                return self.respond(200,{'user':user},headers=self.remember(user,[self.cookie(token,SESSION_SECONDS)]))
            if path=='/web/logout':
                access.logout(self.token())
                return self.respond(200,{'status':'closed'},headers=[self.cookie('',0)])
            user=self.user()
            if path=='/web/password':
                token=access.change_password(user['id'],body.get('current'),body.get('new'),self.visitor())
                return self.respond(200,{'status':'changed'},headers=self.remember(user,[self.cookie(token,SESSION_SECONDS)]))
            if path=='/web/invites/create':return self.respond(200,access.invite(user['id'],body.get('display',''),body.get('power') is True))
            if path=='/web/invites/cancel':return self.respond(200,access.cancel_invite(user['id'],body.get('id')))
            if path=='/web/users/remove':return self.respond(200,access.remove_user(user['id'],body.get('id')))
            if not path.startswith('/api/'):raise APIError(404,'No encontrado.')
            self.allow(user,path)
            self.respond(200,self.server.deck.dispatch(path,body,self.authenticate()))
        except APIError as exc:self.respond(exc.status,{'error':str(exc)})
        except ValueError as exc:self.respond(400,{'error':str(exc) if not isinstance(exc,json.JSONDecodeError) else 'JSON no válido.'})
        except (TypeError,KeyError,AttributeError,RecursionError):self.respond(400,{'error':'Datos no válidos o demasiado anidados.'})
        except (BrokenPipeError,ConnectionResetError):pass
        except Exception as exc:
            LOG.exception('Falló una acción web');self.respond(500,{'error':str(exc) if isinstance(exc,RuntimeError) else 'No se pudo completar la acción.'})

def start_web(deck,port=WEB_PORT,local_test=False):
    """Abre el listener web en 127.0.0.1 y lo deja a cargo de deck.close()."""
    access=WebAccess(deck,local_test)
    server=WebServer(('127.0.0.1',port),deck,access)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    deck.servers.append(server);deck.web=access;deck.web_port=server.server_port
    return access,server

def start_if_enabled(deck,port=WEB_PORT):
    """Solo arranca si ya se preparó desde la PC: activado, con sitio y con al menos un usuario."""
    try:
        store=read_json(Path(deck.data)/'web-access.json',{})
        if not (store.get('enabled') and store.get('host') and store.get('users')):return None
        access,_=start_web(deck,port)
        deck.event('Acceso web activo para '+access.host)
        return access
    except Exception:
        # El acceso web es opcional: si falla, el receptor y los celulares siguen funcionando.
        LOG.exception('No se pudo iniciar el acceso web')
        deck.event('El acceso web no pudo iniciar. Revisa el registro.')
        return None
