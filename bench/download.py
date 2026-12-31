"""How much there is to download for PostHog on your own server: python3 bench/download.py [arm64|amd64] [commit]

It reads docker-compose.hobby.yml from PostHog's repository, asks the registries how large the images in it are, and
counts a layer that several images share once. It needs the docker command and PyYAML, but downloads no image."""
import json, re, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
arch, commit = (sys.argv[1:] + ['arm64', 'master'][len(sys.argv) - 1:])[:2]
get = lambda f: subprocess.run(['curl', '-fsSL', f'https://raw.githubusercontent.com/PostHog/posthog/{commit}/{f}'], check=True, capture_output=True, text=True).stdout

try: import yaml
except ImportError: sys.exit('This needs PyYAML: pip install pyyaml')
hobby, common = (yaml.safe_load(get(f'docker-compose.{f}.yml'))['services'] for f in ('hobby', 'base'))

def image(service):
    if 'image' in service: return re.sub(r'\$\{[A-Z0-9_]+:-([^}]*)\}', r'\1', service['image'].replace('$REGISTRY_URL', 'posthog/posthog').replace('$POSTHOG_APP_TAG', 'latest'))
    e = service.get('extends')
    if isinstance(e, dict): return image((common if 'base' in e.get('file', '') else hobby)[e['service']])
    return image(hobby[e]) if e else None
images = sorted({i for i in map(image, hobby.values()) if i})

def layers(ref):
    r = subprocess.run(['docker', 'manifest', 'inspect', '-v', ref], capture_output=True, text=True)
    if r.returncode: return ref, None
    found = json.loads(r.stdout)
    for m in found if isinstance(found, list) else [found]:
        p = m['Descriptor'].get('platform', {})
        if p.get('architecture') == arch and p.get('os') == 'linux': return ref, {l['digest']: l['size'] for l in (m.get('OCIManifest') or m['SchemaV2Manifest'])['layers']}
    return ref, None
every = {}
with ThreadPoolExecutor(6) as pool:
    for ref, l in sorted(pool.map(layers, images), key=lambda x: -sum((x[1] or {}).values())):
        print(f"{sum((l or {}).values()) / 1e6:9.1f} MB  {ref}{'' if l else '  (not for ' + arch + ')'}"); every.update(l or {})
print(f'{len(hobby)} services, {len(images)} images, {sum(every.values()) / 1e9:.2f} GB to download')
