"""Preparar el acceso web desde la PC. Las contraseñas se escriben aquí, nunca viajan por chat.

Cierra Eddy Deck (Salir, junto al reloj) antes de usarlo: los cambios se leen al abrirlo.

  web_access.py estado
  web_access.py sitio deck.ejemplo.com      el nombre público que usará el túnel
  web_access.py crear USUARIO "Nombre"      crea a quien administra; pide la contraseña dos veces
  web_access.py clave USUARIO               restablece una contraseña y cierra sus sesiones
  web_access.py quitar USUARIO              quita un acceso
  web_access.py activar | desactivar        enciende o apaga el acceso web
"""
import getpass,socket,sys,threading
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from companion.core import APIError,LOCAL_PORT,read_json
from companion.storage import data_root
from companion.web import WebAccess,clean_host

class Files:
    """Lo mínimo del receptor que necesita WebAccess cuando Eddy Deck está cerrado."""
    def __init__(self,data):
        self.data=Path(data);self.lock=threading.RLock();self.sessions={}
        self.devices=read_json(self.data/'devices.json',[])

def receiver_running():
    try:
        with socket.create_connection(('127.0.0.1',LOCAL_PORT),timeout=.4):return True
    except OSError:return False

def ask_password():
    first=getpass.getpass('Contraseña (mínimo 10 caracteres, no se muestra): ')
    if first!=getpass.getpass('Repítela: '):raise ValueError('Las dos contraseñas no coinciden.')
    return first

def main(args):
    if not args or args[0] in ('-h','--help','ayuda'):print(__doc__);return 0
    command=args[0];data=data_root()
    if command!='estado' and receiver_running():
        print('Eddy Deck está abierto. Sal desde el icono junto al reloj y vuelve a intentarlo.');return 1
    data.mkdir(parents=True,exist_ok=True)
    access=WebAccess(Files(data))
    if command=='estado':
        print('Acceso web:','activado' if access.store['enabled'] else 'desactivado')
        print('Sitio:',access.host or '(sin definir)')
        for user in access.store['users']:
            info=access.public(user)
            print(f"  {info['name']:<20} {info['display']:<24} {'administra' if info['role']=='owner' else 'invitado':<11} {'activo' if info['active'] else 'revocado'}")
        if not access.store['users']:print('  (sin usuarios)')
    elif command=='sitio' and len(args)==2:
        access.store['host']=clean_host(args[1]);access.save();print('Sitio guardado:',access.host)
    elif command=='crear' and len(args) in (2,3):
        user=access.create_user(args[1],args[2] if len(args)==3 else args[1],ask_password(),'owner')
        print(f"Listo: {user['name']} administra el acceso web.")
    elif command=='clave' and len(args)==2:
        access.set_password(args[1],ask_password());print('Contraseña cambiada. Sus sesiones abiertas se cerraron.')
    elif command=='quitar' and len(args)==2:
        access.remove_by_name(args[1].strip().lower());print('Acceso quitado.')
    elif command in ('activar','desactivar') and len(args)==1:
        if command=='activar' and not (access.host and access.store['users']):
            print('Antes define el sitio y crea al menos un usuario.');return 1
        access.store['enabled']=command=='activar';access.save()
        print('Acceso web activado. Abre Eddy Deck para que empiece a atender.' if access.store['enabled'] else 'Acceso web desactivado.')
    else:
        print(__doc__);return 1
    return 0

if __name__=='__main__':
    try:sys.exit(main(sys.argv[1:]))
    except (ValueError,APIError,RuntimeError) as error:
        print('No se pudo:',error);sys.exit(1)
