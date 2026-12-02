"""Servidor de prueba del acceso web, en modo simulado.

No abre ni cierra nada en Windows (dry_run) y usa datos aparte del programa real.
Crea un usuario de prueba con una contraseña al azar y la deja en
.build/web-test-data/credenciales-prueba.json para quien pruebe en el navegador.

Uso:  .build\\venv\\Scripts\\python.exe scripts\\web_test_server.py
Abre: http://127.0.0.1:48092/
"""
import secrets,shutil,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from companion.core import Deck,start,atomic_json
from companion.web import start_web

PORT=48092
root=Path(__file__).resolve().parents[1]
data=root/'.build/web-test-data'
shutil.rmtree(data,ignore_errors=True)
deck=Deck(data,root,dry_run=True)
start(deck,local_port=48093,port=48094,bind='127.0.0.1');deck.refresh()
access,server=start_web(deck,port=PORT,local_test=True)
password=secrets.token_urlsafe(12)
access.create_user('prueba','Persona de prueba',password,'owner')
atomic_json(data/'credenciales-prueba.json',{'url':f'http://127.0.0.1:{PORT}/','usuario':'prueba','contrasena':password,'nota':'Solo para pruebas locales; se regenera en cada arranque.'})
print(f'Acceso web de prueba en http://127.0.0.1:{PORT}/ (modo simulado)',flush=True)
while True:time.sleep(1)
