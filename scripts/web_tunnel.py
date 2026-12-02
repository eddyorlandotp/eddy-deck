"""Mantiene abierto, sin ventana, el túnel de Cloudflare del acceso web.

cloudflared se reconecta solo cuando falla la red; este lanzador solo lo vuelve
a abrir si el programa termina. No instala ningún servicio de Windows.

  pythonw scripts\\web_tunnel.py           abre el túnel y lo vigila (sin ventana)
  python  scripts\\web_tunnel.py estado    dice si está abierto
  python  scripts\\web_tunnel.py detener   lo cierra

Registro: %USERPROFILE%\\.eddydeck\\tunnel.log
"""
import ctypes,os,shutil,subprocess,sys,time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from companion.storage import data_root

CONFIG=Path(os.environ.get('USERPROFILE',str(Path.home())))/'.cloudflared'/'eddy-deck.yml'
MUTEX='Local\\EddyDeckWebTunnel'
HIDDEN=0x08000000
K=ctypes.WinDLL('kernel32',use_last_error=True)
K.CreateMutexW.argtypes=[ctypes.c_void_p,ctypes.c_int,ctypes.c_wchar_p];K.CreateMutexW.restype=ctypes.c_void_p
K.OpenMutexW.argtypes=[ctypes.c_uint32,ctypes.c_int,ctypes.c_wchar_p];K.OpenMutexW.restype=ctypes.c_void_p
K.CloseHandle.argtypes=[ctypes.c_void_p]

def cloudflared():
    found=shutil.which('cloudflared')
    if found:return Path(found)
    for root in (os.environ.get('ProgramFiles(x86)'),os.environ.get('ProgramFiles')):
        candidate=Path(root or '')/'cloudflared'/'cloudflared.exe'
        if root and candidate.is_file():return candidate
    raise RuntimeError('No se encontró cloudflared. Instálalo con: winget install Cloudflare.cloudflared')

def running():
    handle=K.OpenMutexW(0x00100000,False,MUTEX)
    if handle:K.CloseHandle(handle)
    return bool(handle)

def stop(flag):
    if not running():print('El túnel no está abierto.');return 0
    flag.write_text('detener',encoding='utf-8')
    until=time.monotonic()+15
    while running() and time.monotonic()<until:time.sleep(.3)
    if running():print('No respondió. Ciérralo desde el Administrador de tareas (pythonw y cloudflared).');return 1
    print('Túnel cerrado.');return 0

def serve(data,flag):
    mutex=K.CreateMutexW(None,False,MUTEX)
    if not mutex or ctypes.get_last_error()==183:return 0   # ya hay otro lanzador abierto
    log=data/'tunnel.log';failures=0
    try:
        exe=cloudflared();flag.unlink(missing_ok=True)
        while True:
            try:
                if log.stat().st_size>5*1024*1024:log.unlink()
            except OSError:pass
            child=subprocess.Popen([str(exe),'tunnel','--config',str(CONFIG),'--logfile',str(log),'--loglevel','info','run'],
                                   stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,creationflags=HIDDEN)
            started=time.monotonic()
            while child.poll() is None:
                time.sleep(2)
                if flag.exists():
                    child.terminate()
                    try:child.wait(timeout=10)
                    except subprocess.TimeoutExpired:child.kill()
                    flag.unlink(missing_ok=True);return 0
            failures=0 if time.monotonic()-started>300 else failures+1
            # Espera creciente (hasta 5 minutos) para no reabrirlo en bucle si algo está mal.
            until=time.monotonic()+min(300,5*2**min(failures,6))
            while time.monotonic()<until:
                if flag.exists():flag.unlink(missing_ok=True);return 0
                time.sleep(2)
    finally:K.CloseHandle(mutex)

def main(args):
    data=data_root();data.mkdir(parents=True,exist_ok=True);flag=data/'tunnel-stop'
    if not args:return serve(data,flag)
    if args==['estado']:print('Túnel abierto.' if running() else 'Túnel cerrado.');return 0
    if args==['detener']:return stop(flag)
    print(__doc__);return 1

if __name__=='__main__':
    try:sys.exit(main(sys.argv[1:]))
    except RuntimeError as error:
        if sys.stdout:print('No se pudo:',error)
        sys.exit(1)
