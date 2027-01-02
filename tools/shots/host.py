"""Run the capture agent inside the disposable desktop."""
import json
import shutil
import shlex
import subprocess


class HostError(RuntimeError):
    pass


class Host:
    def __init__(self, cfg):
        self.cfg = cfg
        self.run_dir = None

    def run(self, command, input=None, check=True, timeout=120):
        """Run a shell command on the host. `input` (bytes or str) goes to stdin only."""
        if isinstance(input, str):
            input = input.encode()
        result = subprocess.run(['bash', '-c', command], input=input,
                                stdin=None if input is not None else subprocess.DEVNULL,
                                capture_output=True, timeout=timeout)
        out = result.stdout.decode(errors='replace')
        if check and result.returncode != 0:
            raise HostError(f'`{command[:120]}` exited {result.returncode}: '
                            f'{result.stderr.decode(errors="replace").strip()[-600:]}')
        return out

    def put(self, local, remote):
        shutil.copyfile(local, remote)

    def agent(self, *args, input=None, check=True, timeout=120):
        """Call RUN/agent.py; returns its JSON reply."""
        if not self.run_dir:
            raise HostError('no run directory on the host yet')
        command = shlex.join(['python3', '-I', f'{self.run_dir}/agent.py', self.run_dir, *map(str, args)])
        out = self.run(command, input=input, check=False, timeout=timeout)
        try:
            reply = json.loads(out.strip().splitlines()[-1]) if out.strip() else {'ok': False, 'error': 'no reply'}
        except ValueError:
            reply = {'ok': False, 'error': out.strip()[-400:]}
        if check and reply.get('ok') is False:
            raise HostError(f'agent {args[0]} failed: {reply.get("error")}')
        return reply

    def cli(self, method, params=None, check=True, timeout=150):
        """putgd-cli on the host, inside the private app environment."""
        args = ['cli', method] + ([json.dumps(params, separators=(',', ':'))] if params is not None else [])
        reply = self.agent(*args, check=False, timeout=timeout)
        if check and not reply.get('ok'):
            raise HostError(f'putgd-cli {method} failed: {json.dumps(reply.get("error"))[:400]}')
        return reply
