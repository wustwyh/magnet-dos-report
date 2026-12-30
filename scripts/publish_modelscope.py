"""Upload only the rendered analysis site to the user's existing Static Studio."""
import argparse
import base64
from datetime import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

PROJECT = Path(__file__).resolve().parents[1]
ROOT = next((p for p in PROJECT.parents if (p/'pipeline').is_dir()), PROJECT)
SITE = PROJECT.parent
REPO = 'wyh666a/dos'
CREDENTIAL = ROOT/'数据/.credentials/modelscope.env'
ALLOWED = {'.html','.js','.css','.json','.csv','.png','.svg','.jpg','.jpeg','.webp','.gif','.woff','.woff2','.ttf'}


def token_from_local():
    token=os.environ.get('MODELSCOPE_API_TOKEN')
    if not token and CREDENTIAL.exists():
        for line in CREDENTIAL.read_text('utf-8-sig').splitlines():
            key,sep,value=line.partition('=')
            if sep and key.strip()=='MODELSCOPE_API_TOKEN':
                token=value.strip().strip('"\'')
    return token


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--run',type=Path,required=True)
    parser.add_argument('--site',type=Path,default=SITE,help='Directory containing the built report')
    parser.add_argument('--wait-hours',type=float,default=0)
    parser.add_argument('--dry-run',action='store_true')
    parser.add_argument('--preflight',action='store_true',help='Read-only metadata and Git push dry-run; no file upload')
    parser.add_argument('--reuse-checkout',type=Path,help='Use a local Studio checkout when its HEAD matches the remote branch')
    parser.add_argument('--remove-chapter',action='append',default=[],help='Remove the rendered file of a retired chapter')
    args=parser.parse_args()
    site=args.site.resolve()
    run=args.run if args.run.is_absolute() else ROOT/'pipeline'/args.run
    run.mkdir(parents=True,exist_ok=True)
    result_path=run/'publication.json'
    def status(**values):
        values.update(studio=REPO,time=datetime.now().astimezone().isoformat())
        result_path.write_text(json.dumps(values,ensure_ascii=False,indent=2),encoding='utf-8')
    stage=run/('publish-site-'+datetime.now().strftime('%Y%m%d-%H%M%S'))
    stage.mkdir(exist_ok=False)
    files=[site/name for name in ('index.html','app.js','manifest.js','style.css')]
    for name in ('chapters','assets','data'):
        files.extend(p for p in (site/name).rglob('*') if p.is_file())
    retired=[]
    for chapter in dict.fromkeys(args.remove_chapter):
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*',chapter):
            raise ValueError(f'Invalid chapter ID: {chapter}')
        path=f'chapters/{chapter}.js'
        if (site/path).exists():
            raise ValueError(f'Chapter is still rendered locally: {chapter}')
        retired.append(path)
    manifest=[]
    for source in files:
        relative=source.relative_to(site)
        allowed=source.suffix.lower() in ALLOWED or relative.as_posix()=='data/collaboration-guide.txt'
        if not allowed or '项目源码' in relative.parts:
            raise ValueError('Non-presentation file in publication allowlist: '+str(relative))
        destination=stage/relative
        destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source,destination)
        manifest.append(dict(path=relative.as_posix(),bytes=destination.stat().st_size,
                             sha256=hashlib.sha256(destination.read_bytes()).hexdigest()))
    (run/'publication-files.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    if args.dry_run:
        status(status='dry_run_only',files=len(manifest),training_code_uploaded=False,site=str(stage))
        print('Publication dry run:',len(manifest),'presentation files; no upload performed.')
        return
    deadline=time.monotonic()+args.wait_hours*3600
    token=token_from_local()
    while not token and time.monotonic()<deadline:
        status(status='waiting_for_local_authorization',files=len(manifest))
        time.sleep(30)
        token=token_from_local()
    if not token:
        status(status='needs_authorization',files=len(manifest))
        raise RuntimeError('Local ModelScope authorization is missing; report build is complete.')
    os.environ['MODELSCOPE_HOME']=str(ROOT/'pipeline/.cache/modelscope-report-publish')
    os.environ['MODELSCOPE_CACHE']=str(ROOT/'pipeline/.cache/modelscope-report-publish/cache')
    from modelscope_hub import HubApi
    api=HubApi(token=token)
    # Studio metadata uses OpenAPI, but the legacy SDK Studio file API can return
    # 404. Use the platform's authenticated Git repository for the static files.
    info=api.get_repo(REPO,'studio')
    if info.sdk_type and info.sdk_type.lower()!='static':
        raise RuntimeError('Target Studio SDK is not Static; no runtime settings changed.')
    user=api.login(token)
    git_token=api._config.load_git_token()
    if not git_token:
        raise RuntimeError('This authorization did not yield a Git write credential; please use a write-permission token.')
    encoded=base64.b64encode(((user.username or 'wyh666a')+':'+git_token).encode()).decode()
    git_env=os.environ.copy()
    git_env.update(GIT_TERMINAL_PROMPT='0', GIT_CONFIG_COUNT='2',
                   GIT_CONFIG_KEY_0='credential.helper',GIT_CONFIG_VALUE_0='',
                   GIT_CONFIG_KEY_1='http.extraHeader',
                   GIT_CONFIG_VALUE_1='Authorization: Basic '+encoded)
    git_env.pop('GIT_TRACE',None)
    git_env.pop('GIT_CURL_VERBOSE',None)
    def git(arguments,cwd=None):
        result=subprocess.run(['git',*arguments],cwd=cwd,env=git_env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=300)
        if result.returncode:
            raise RuntimeError(('Git failed: '+result.stderr).replace(token,'[redacted]').replace(git_token,'[redacted]').replace(encoded,'[redacted]'))
        return result.stdout.strip()
    if args.preflight:
        clone=run/('publish-preflight-'+datetime.now().strftime('%Y%m%d-%H%M%S'))
        git(['clone','--depth','1','https://www.modelscope.cn/studios/'+REPO+'.git',str(clone)])
        branch=git(['branch','--show-current'],clone)
        git(['push','--dry-run','origin','HEAD:'+branch],clone)
        status(status='preflight_passed_no_upload',files=len(manifest),sdk=info.sdk_type,
               note='Git dry-run only; no report files or deployment submitted')
        print('Static Studio and authenticated Git dry-run passed; no report files uploaded.')
        return
    remote_url='https://www.modelscope.cn/studios/'+REPO+'.git'
    def clone_metadata(directory):
        # Keep unrelated reports in the index without downloading the whole Studio.
        git(['clone','--filter=blob:none','--no-checkout','--depth','1',remote_url,str(directory)])
        git(['read-tree','HEAD'],directory)
        config = git(['ls-tree','--name-only','HEAD','--','.gitattributes','.gitignore'],directory)
        if config:
            git(['checkout-index','--',*config.splitlines()],directory)
    cached=args.reuse_checkout
    if cached is None:
        for candidate in sorted(run.glob('publish-git-*'), reverse=True):
            try:
                if git(['remote','get-url','origin'],candidate)==remote_url and git(['rev-parse','--verify','HEAD'],candidate):
                    cached=candidate
                    break
            except RuntimeError:
                continue
    error=None
    for attempt in range(1,4):
        try:
            status(status='uploading',files=len(manifest),attempt=attempt)
            clone=run/('publish-git-'+datetime.now().strftime('%Y%m%d-%H%M%S')+f'-{attempt}')
            if cached and any((cached/'.git/objects/pack').glob('*.promisor')):
                cached=None
            if cached:
                cached_branch=git(['branch','--show-current'],cached)
                if not cached_branch or git(['remote','get-url','origin'],cached)!=remote_url:
                    raise ValueError('Cached checkout must have the target Studio as origin and an active branch')
                remote_ref=git(['ls-remote',remote_url,'refs/heads/'+cached_branch]).split()
                if remote_ref and git(['rev-parse','HEAD'],cached)==remote_ref[0]:
                    git(['clone','--local','--no-hardlinks','--branch',cached_branch,str(cached.resolve()),str(clone)])
                    git(['remote','set-url','origin',remote_url],clone)
                else:
                    clone_metadata(clone)
            else:
                clone_metadata(clone)
            branch=git(['branch','--show-current'],clone)
            for item in manifest:
                destination=clone/item['path']
                if not destination.resolve().is_relative_to(clone.resolve()):
                    raise ValueError('Publication path escapes cloned repository')
                destination.parent.mkdir(parents=True,exist_ok=True)
                shutil.copy2(stage/item['path'],destination)
            git(['add','--',*[m['path'] for m in manifest]],clone)
            if retired:
                git(['rm','--ignore-unmatch','--',*retired],clone)
            if git(['diff','--cached','--no-renames','--name-only'],clone):
                # Only unchanged entries may be missing locally. The fresh index
                # contains HEAD and the whitelisted rendered files staged above.
                parent=git(['rev-parse','HEAD'],clone)
                tree=git(['write-tree','--missing-ok'],clone)
                new_head=git(['-c','user.name=DOS report update','-c','user.email=reports@localhost',
                              'commit-tree',tree,'-p',parent,'-m','Update experimental result visualizations'],clone)
                git(['update-ref','HEAD',new_head,parent],clone)
                git(['-c','http.postBuffer=67108864','push','--no-thin','origin','HEAD:'+branch],clone)
            commit=git(['rev-parse','HEAD'],clone)
            remote_commit=git(['ls-remote','origin','refs/heads/'+branch],clone).split()[0]
            if commit!=remote_commit:
                raise RuntimeError('Remote Git commit verification incomplete')
            cached=clone
            api.deploy_repo(REPO,repo_type='studio')
            status(status='uploaded_and_deployment_requested',files=len(manifest),
                   remote_commit_verified=commit,training_code_uploaded=False,
                   url='https://www.modelscope.cn/studios/'+REPO)
            print('Uploaded result visualizations only; remote file list verified; deployment requested.')
            return
        except Exception as exc:
            error=(type(exc).__name__+': '+str(exc)).replace(token,'[redacted]').replace(git_token,'[redacted]').replace(encoded,'[redacted]')
            status(status='retrying' if attempt<3 else 'failed',attempt=attempt,error=error)
            if attempt<3:time.sleep(30*attempt)
    raise RuntimeError(error)


if __name__=='__main__':main()
