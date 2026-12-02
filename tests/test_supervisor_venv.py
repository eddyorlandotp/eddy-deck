import os,subprocess,sys,time,unittest
from unittest import mock
from companion import supervisor

class WorkerIdentity(unittest.TestCase):
    """Desde el código, dentro de un venv de Windows, python.exe es un lanzador:
    el receptor que escribe runtime.json es su proceso hijo, no el que creó el vigilante."""
    def test_installed_program_is_its_own_worker(self):
        with mock.patch.object(sys,'frozen',True,create=True):
            self.assertEqual(supervisor.worker_pid(111,lambda pid:222),111)
    def test_without_a_venv_the_child_is_the_worker(self):
        with mock.patch.object(sys,'prefix',sys.base_prefix):
            self.assertEqual(supervisor.worker_pid(111,lambda pid:222),111)
    def test_in_a_venv_the_launchers_child_is_the_worker(self):
        with mock.patch.object(sys,'prefix',sys.base_prefix+'-venv'):
            self.assertEqual(supervisor.worker_pid(111,lambda pid:222),222)
            self.assertEqual(supervisor.worker_pid(111,lambda pid:None),111)
            def broken(pid):raise OSError('sin acceso')
            self.assertEqual(supervisor.worker_pid(111,broken),111)
    @unittest.skipUnless(os.name=='nt','Solo Windows')
    def test_real_child_reports_the_pid_the_supervisor_resolves(self):
        child=subprocess.Popen([sys.executable,'-c','import os,sys,time;print(os.getpid(),flush=True);time.sleep(30)'],stdout=subprocess.PIPE,text=True)
        try:
            reported=int(child.stdout.readline())
            until=time.monotonic()+5;resolved=supervisor.worker_pid(child.pid)
            while resolved!=reported and time.monotonic()<until:
                time.sleep(.1);resolved=supervisor.worker_pid(child.pid)
            self.assertEqual(resolved,reported)
            self.assertIsNone(supervisor.child_process(reported))
        finally:
            child.kill();child.wait(timeout=10);child.stdout.close()

if __name__=='__main__':unittest.main()
