import os,json,subprocess
from pathlib import Path

repo=os.environ['GITHUB_REPOSITORY']
base='repos/'+repo
parent='repos/crysister/rtl9617c-wfo'
preview=os.getenv('PREVIEW')=='true'


def api(path,*args):
    data=subprocess.check_output(['gh','api',path,*args],text=True)
    return json.loads(data) if data else None


def note(msg):
    print(msg)
    with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as f:print('- '+msg,file=f)


up=api(parent+'/commits/main')['sha']
old=api(base+'/git/ref/heads/main')['object']['sha']
if old!=up:
    if api(parent+'/compare/ynby233:main...main')['status']!='ahead':
        raise SystemExit('Mirror diverged. Preserve current main.')
    if not preview:
        api(base+'/merge-upstream','-X','POST','-f','branch=main')
        up=api(base+'/git/ref/heads/main')['object']['sha']
note('main → '+up[:10])
frozen=set(Path('frozen').read_text().splitlines())
failed=[]
for page in api(base+'/branches?per_page=100','--paginate','--slurp'):
    for b in page:
        name,sha=b['name'],b['commit']['sha']
        if not name.startswith('experimental/'):continue
        try:
            prs=api(parent+'/pulls','-X','GET','-f','state=all','-f','head=ynby233:'+name,'-f','per_page=100')
            if any(i['state']=='open' for i in prs) or api(base+'/pulls','-X','GET','-f','state=open','-f','head=ynby233:'+name):
                note(name+' protected while under review')
            elif any(i['merged_at'] and i['head']['sha']==sha for i in prs) and not b['protected']:
                note(name+' upstream merged, prune unchanged branch')
                if not preview and api(base+'/git/ref/heads/'+name)['object']['sha']==sha:
                    api(base+'/git/refs/heads/'+name,'-X','DELETE')
            elif name in frozen or prs:
                note(name+' frozen or closed unmerged; keep')
            elif sha!=up and api(base+'/compare/'+sha+'...'+up)['ahead_by']:
                note(name+' clean merge requested')
                if not preview:api(base+'/merges','-X','POST','-f','base='+name,'-f','head='+up)
        except subprocess.CalledProcessError:
            failed.append(name)
if failed:raise SystemExit('Preserved blocked branches: '+', '.join(failed))
