"""Stage the release on the existing Windows ECS; never print credentials."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
from dotenv import dotenv_values, set_key

OLD = Path(r"C:\Users\Administrator\Desktop\System\backend\backend")
ROOT = Path(r"C:\opt\party-building-20261021")
BACKUP = Path(r"C:\opt\party-backup-20261021")
ARCHIVE = Path(r"C:\opt\party-building-20261021.tar.gz")

def run():
    if ROOT.exists() or BACKUP.exists():
        raise RuntimeError("Target already exists; inspect before retrying")
    BACKUP.mkdir()
    shutil.copy2(OLD / '.env', BACKUP / 'old.env')
    shutil.copy2(r'C:\nginx\conf\nginx.conf', BACKUP / 'nginx.conf')
    subprocess.run(['reg', 'export', r'HKLM\SYSTEM\CurrentControlSet\Services\PartyBackend', str(BACKUP / 'PartyBackend.reg'), '/y'], check=True, capture_output=True)
    v = dotenv_values(OLD / '.env')
    env = dict(os.environ, MYSQL_PWD=v['MYSQL_PASSWORD'])
    dump = Path(r'C:\Program Files\MySQL\MySQL Server 8.0\bin\mysqldump.exe')
    with (BACKUP / 'database.sql').open('wb') as f:
        result = subprocess.run([str(dump), '--host='+v['MYSQL_HOST'], '--user='+v['MYSQL_USER'], '--port='+v.get('MYSQL_PORT','3306'), '--single-transaction', '--no-tablespaces', '--set-gtid-purged=OFF', '--default-character-set=utf8mb4', v['MYSQL_DATABASE']], env=env, stdout=f, stderr=subprocess.PIPE)
    if result.returncode:
        raise RuntimeError('Database backup failed: '+result.stderr.decode(errors='replace'))
    shutil.copytree(OLD / 'uploads', BACKUP / 'uploads')
    shutil.copytree(OLD / 'data', BACKUP / 'data')
    ROOT.mkdir()
    with tarfile.open(ARCHIVE) as tf:
        for member in tf.getmembers():
            dest = (ROOT / member.name).resolve()
            if not dest.is_relative_to(ROOT.resolve()) or member.issym() or member.islnk():
                raise RuntimeError('Unsafe archive member')
        tf.extractall(ROOT)
    candidates = list(ROOT.rglob('requirements.txt'))
    if len(candidates) != 1:
        raise RuntimeError('Cannot identify release backend')
    backend = candidates[0].parent
    shutil.copy2(OLD / '.env', backend / '.env')
    shutil.copytree(OLD / 'data', backend / 'data', dirs_exist_ok=True)
    # Relative stored file paths remain valid via a directory junction.
    subprocess.run(['cmd','/c','mklink','/J',str(backend/'uploads'),str(OLD/'uploads')],check=True,capture_output=True)
    updates = {'DEEPSEEK_MODEL':'deepseek-v4-flash','REVIEW_IDENTITY_CHECK_ENABLED':'false','MAX_BATCH_UPLOADS':'100','REVIEW_CONCURRENCY':'4','REVIEW_BATCH_CONCURRENCY':'2','DEEPSEEK_MAX_CONCURRENCY':'8','DEEPSEEK_INTERACTIVE_CONCURRENCY':'6','DEEPSEEK_REVIEW_CONCURRENCY':'4','DEEPSEEK_PER_KEY_CONCURRENCY':'4'}
    if not v.get('TAVILY_API_KEYS'):
        keys = set()
        for source in (OLD/'app').rglob('*.py'):
            keys.update(re.findall(r'tvly-[A-Za-z0-9_-]+', source.read_text(encoding='utf-8',errors='ignore')))
        if keys:
            updates['TAVILY_API_KEYS'] = ','.join(sorted(keys))
    for key,value in updates.items():
        set_key(str(backend/'.env'), key, value)
    (BACKUP/'release.json').write_text(json.dumps({'backend':str(backend),'root':str(ROOT),'old_backend':str(OLD)},indent=2),encoding='utf-8')
    print(json.dumps({'backup':str(BACKUP),'database_bytes':(BACKUP/'database.sql').stat().st_size,'backend':str(backend)}))

if __name__ == '__main__':
    run()
