from pathlib import Path
import getpass, json, os, re
root=Path(__file__).resolve().parent
url=input('Supabase Project URL: ').strip().rstrip('/')
if not re.fullmatch(r'https://[a-zA-Z0-9-]+\.supabase\.co',url):
    raise SystemExit('Use https://PROJECT_REF.supabase.co')
key=input('Publishable key (sb_publishable_...): ').strip()
if not key.startswith('sb_publishable_'): raise SystemExit('Use the publishable key, not the secret key.')
secret=getpass.getpass('Secret key (sb_secret_..., hidden): ').strip()
if not secret.startswith('sb_secret_'): raise SystemExit('Use a Supabase secret key.')
page=input('GitHub Pages URL (Enter to skip for now): ').strip()
if page and not page.startswith('https://'): raise SystemExit('Use an HTTPS URL.')
private=Path.home()/'.bloom_cloud.json'
fd=os.open(private,os.O_WRONLY|os.O_CREAT|os.O_TRUNC,0o600)
with os.fdopen(fd,'w') as f: json.dump({'url':url,'secret':secret,'page':page},f)
os.chmod(private,0o600)
(root/'docs'/'config.js').write_text('window.BLOOM_CLOUD = '+json.dumps({'url':url,'key':key})+';\n')
print('OK: docs/config.js generated; private key stored outside project:',private)
