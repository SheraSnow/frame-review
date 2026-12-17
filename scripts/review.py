#!/usr/bin/env python3
"""FrameReview 1.1. Offline board builder and versioned decision store."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile
import uuid
from datetime import datetime, timezone

VERSION = 1
KINDS = {ext: kind for kind, exts in [
    ('image', 'jpg jpeg png webp gif avif'), ('video', 'mp4 m4v mov webm')
] for ext in exts.split()}
AUDIO={s:'audio' for s in ['mp3','m4a','wav','ogg','aac']}
LABELS = {'pending':'待审阅', 'changes':'需修改', 'review':'待复审', 'approved':'已通过'}
ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}')
TOKEN = re.compile(r'[0-9a-f]{32}')
TEMPLATE = Path(__file__).resolve().parent.parent/'assets'/'review.html'
MAX_FILE = 16 * 1024 * 1024

def fail_if(test, msg):
    if test:
        raise ValueError(msg)

def utc():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')

def js(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':'),allow_nan=False)

def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1048576), b''):
            h.update(block)
    return h.hexdigest()

def atomic(path, data):
    path.parent.mkdir(exist_ok=True,parents=True)
    tmp = tempfile.NamedTemporaryFile(dir=path.parent,delete=False)
    try:
        with tmp:
            tmp.write(data.encode() if isinstance(data,str) else data)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp.name,path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)

def valid_text(x,limit):
    return isinstance(x,str) and len(x)<=limit and '\0' not in x

def validate_id(s):
    fail_if(not isinstance(s,str) or not ID.fullmatch(s),'镜号仅限英文、数字、横线和下划线，最长 64 字符')

def state(v):
    if v['events']:
        return v['events'][-1]['state']
    return 'pending' if v['n']==1 else 'review'

def media_path(v):
    ext=v['path'].rsplit('.',1)[-1]
    sha=v['sha']
    fail_if(not re.fullmatch('[a-f0-9]{64}',sha) or ext not in {**KINDS,**AUDIO} or
            v['path']!='media/'+sha+'.'+ext or v['kind']!={**KINDS,**AUDIO}[ext],'素材路径或类型异常')
    p=root/v['path']
    fail_if(p.is_symlink(),'不允许素材链接跳出项目')
    return p

def snapshot(file,required=None):
    src=Path(file).expanduser()
    ext=src.suffix[1:].lower()
    choices=AUDIO if required=='audio' else KINDS
    fail_if(not src.is_file() or src.stat().st_size==0 or ext not in choices or (required and choices[ext]!=required),'素材不存在、为空或格式不支持：'+str(src))
    sha=digest(src)
    v=dict(path='media/'+sha+'.'+ext,sha=sha,kind=choices[ext],size=src.stat().st_size,name=src.name)
    target=media_path(v)
    if target.exists():
        fail_if(digest(target)!=sha,'已有快照损坏。请先 check 并从备份恢复')
    else:
        with tempfile.NamedTemporaryFile(dir=target.parent,delete=False) as tmp:
            try:
                with src.open('rb') as f:
                    shutil.copyfileobj(f,tmp)
                tmp.close()
                fail_if(digest(Path(tmp.name))!=sha,'复制期间内容变化，请重试')
                os.replace(tmp.name,target)
            finally:
                Path(tmp.name).unlink(missing_ok=True)
    return v

def attach_film(d,args):
    import math
    rows=json.loads(args.timeline.read_text(encoding='utf-8-sig'))
    fail_if(not isinstance(rows,list) or not rows,'时间线应为非空镜头列表')
    def seconds(x):
        fail_if(type(x) not in (int,float) or not math.isfinite(x) or x<0,'时间必须为非负秒数')
        return x
    cursor=0
    clean=[]
    for row in rows:
        sid=row['id']
        validate_id(sid)
        fail_if(sid not in d['shots'],'未知镜号 '+sid)
        start,end=seconds(row['start']),seconds(row['end'])
        fail_if(abs(start-cursor)>.002 or end<=start,'时间线须从 0 开始连续且不重叠')
        cue=dict(id=sid,start=start,end=end,offset=seconds(row.get('offset',0)),version=d['shots'][sid]['versions'][-1]['n'])
        for field in ('note','zh','en'):
            value=row.get(field,'')
            fail_if(not valid_text(value,600),'文案过长或格式错误')
            cue[field]=value
        a,b=seconds(row.get('in',start)),seconds(row.get('out',end))
        fail_if(not start<=a<b<=end,'字幕时间须位于镜头内')
        cue.update(captionStart=a,captionEnd=b)
        cursor=end
        clean.append(cue)
    film=dict(master=snapshot(args.video),tracks={},cuts=clean)
    fail_if(film['master']['kind']!='video','全片需要视频文件')
    for field in ('voice','music','effects'):
        path=getattr(args,field)
        if path:film['tracks'][field]=snapshot(path,'audio')
    if args.poster:film['poster']=snapshot(args.poster,'image')
    d['film']=film
    build(d)
    print('全片已接入',len(clean),'个片段，',len(film['tracks']),'条独立音轨')

def film_files(d):
    if d.get('film'):
        f=d['film']
        yield f['master']
        yield from f['tracks'].values()
        if 'poster' in f:yield f['poster']

def build(d,save=True):
    template=TEMPLATE.read_text(encoding='utf8')
    fail_if(template.count('__PROJECT_DATA__')!=1,'模板损坏')
    if d.get('film'):
        film=TEMPLATE.with_name('film.html').read_text(encoding='utf8')
        css,markup,script=film.split('<!-- SLOT -->')
        template=template.replace('</style>',css+'</style>',1).replace('<div class="row" id="filters">',markup+'<div class="row" id="filters">',1).replace('</script></body>',script+'</script></body>',1)
    blob=js(d)
    html=template.replace('__PROJECT_DATA__',blob.replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026'))
    if save:
        atomic(current,blob+'\n')
    atomic(root/'review.html',html)

def load():
    fail_if(not current.exists(),'找不到项目。先 init 或用 --project 指定项目目录')
    d=json.loads(current.read_text(encoding='utf8'))
    fail_if(d['schema']!=VERSION or not TOKEN.fullmatch(d['project']),'项目格式不兼容')
    for sid,s in d['shots'].items():
        validate_id(sid)
        fail_if(s['id']!=sid or not s['versions'],'镜号或版本异常')
        for n,v in enumerate(s['versions'],1):
            media_path(v)
            fail_if(v['n']!=n,'版本号异常')
    for v in film_files(d):media_path(v)
    return d

def add(d,args):
    files=[]
    for name in args.files:
        p=Path(name).expanduser()
        if p.is_dir():
            files+=sorted((f for f in p.iterdir() if f.is_file() and not f.is_symlink() and
                           f.suffix[1:].lower() in KINDS),key=lambda f:f.name.casefold())
        else:
            files.append(p)
    fail_if(not files,'未找到支持的图片或视频')
    fail_if((args.id or args.title) and len(files)!=1,'指定镜号或标题时仅能添加一个文件')
    occupied={k.lower() for k in d['shots']}
    fail_if(not valid_text(args.chapter,160) or not valid_text(args.title or '',200),'标题或章节过长')
    count=1
    ids=[]
    for p in files:
        match=re.match(r'^(S\d+[A-Za-z]?)(?=$|[ _.-])',p.stem,re.I)
        sid=args.id or (match[1].upper() if match else None)
        if sid is None:
            while ('f%04d'%count) in occupied:
                count+=1
            sid='F%04d'%count
        validate_id(sid)
        fail_if(sid.lower() in occupied,'镜号重复：'+sid+'。替换请用 update，独立素材请指定 --id')
        occupied.add(sid.lower())
        ids.append(sid)
    for sid,p in zip(ids,files):
        title=args.title or re.sub(r'^'+re.escape(sid)+r'[ _.-]*','',p.stem,flags=re.I) or sid
        v=dict(snapshot(p),n=1,round=d['round'],change='',events=[])
        d['shots'][sid]=dict(id=sid,title=title,chapter=args.chapter,versions=[v])
    build(d)
    print('已添加',len(files),'项。',root/'review.html')

def update(d,args):
    s=d['shots'].get(args.id)
    fail_if(not s,'未知镜号')
    prev=s['versions'][-1]
    fail_if(args.base!=prev['n'],'素材已更新，请重新查 status / tasks')
    fail_if(state(prev)=='approved' and not args.reopen,'已通过。仅在用户明确要求替换时使用 --reopen')
    v=snapshot(args.file)
    fail_if(v['sha']==prev['sha'],'文件内容未变，不创建新版本')
    fail_if(not args.note.strip() or len(args.note)>2000,'请填写 1–2000 字修改说明')
    d['round']=max(d['round'],prev['round']+1)
    s['versions'].append(dict(v,n=prev['n']+1,round=d['round'],change=args.note,events=[]))
    build(d)
    print(args.id,'v'+str(prev['n']+1),'待复审 · 第',d['round'],'轮')

def read_report(path):
    fail_if(path.stat().st_size>MAX_FILE,'意见文件过大，请按批次保存')
    raw=path.read_bytes()
    block=raw.decode('utf-8-sig').strip()
    if block.startswith('# '):
        m=re.search(r'\n~~~frame-review\n([^\n]+)\n~~~\Z',block)
        fail_if(not m,'请导入看板保存的完整 Markdown 意见文件')
        block=m[1]
    packet=json.loads(block)
    fail_if(packet['schema']!=VERSION or not TOKEN.fullmatch(packet['batch']),'意见文件格式异常')
    fail_if(not isinstance(packet['items'],list) or not packet['items'],'没有审批变化')
    seen=set()
    for r in packet['items']:
        sid=r['id']
        validate_id(sid)
        fail_if(sid in seen,'同一份意见包含重复镜号')
        seen.add(sid)
        fail_if(not isinstance(r['version'],int) or not isinstance(r['sha'],str) or
            r['state'] not in LABELS or not valid_text(r['text'],4000) or
            not TOKEN.fullmatch(r['key']) or not isinstance(r['parents'],list) or
            not all(TOKEN.fullmatch(k) for k in r['parents']) or
            not isinstance(r['marks'],list) or len(r['marks'])>200,'审批字段异常')
        for m in r['marks']:
            fail_if(type(m['ms'])!=int or not 0<=m['ms']<=864000000 or
                    not valid_text(m['text'],1000) or not m['text'].strip(),'时间批注异常')
        fail_if(r['state']=='changes' and not (r['text'].strip() or r['marks']),'需要修改但缺少意见')
    return packet,raw

def import_file(d,path):
    packet,raw=read_report(path)
    fail_if(packet['project']!=d['project'],'项目不匹配，未写入')
    batch=packet['batch']
    sha=hashlib.sha256(raw).hexdigest()
    archived=meta/'history'/(batch+'.md')
    if batch in d['imports']:
        fail_if(d['imports'][batch]['sha']!=sha,'批次 ID 冲突，未覆盖')
        print('已导入该批次，跳过重复记录')
        return
    fail_if(archived.exists() and digest(archived)!=sha,'同名历史文件不一致')
    conflicts=[]
    count=0
    accepted=[]
    for row in packet['items']:
        sid=row['id']
        s=d['shots'].get(sid)
        v=s['versions'][-1] if s else None
        if s and any(e['key']==row['key'] for ver in s['versions'] for e in ver['events']):
            continue
        if not v or v['n']!=row['version'] or v['sha']!=row['sha']:
            conflicts.append([sid,'旧版本或未知镜号'])
            continue
        ev=v['events']
        if ev and ev[-1]['key'] not in row['parents']:
            conflicts.append([sid,'决定冲突'])
            continue
        if not media_path(v).is_file() or digest(media_path(v))!=v['sha']:
            conflicts.append([sid,'素材已变化'])
            continue
        event={k:row[k] for k in ('key','text','marks','state')}
        event.update(at=utc(),batch=batch)
        accepted.append(sid)
        ev.append(event)
        count+=1
    if not archived.exists():
        atomic(archived,raw)
    d['imports'][batch]=dict(sha=sha,at=utc(),conflicts=conflicts,accepted=accepted)
    build(d)
    print(js(dict(imported=count,skipped=len(packet['items'])-count,conflicts=conflicts[:10],archive='.review/history/'+archived.name)))
    if conflicts:
        print('存在冲突。请查看保留的意见，向审阅人核实；当前决定未被覆盖。',file=sys.stderr)
        return 2

def reports():
    visible=list((root/'reviews').glob('*.md'))+list(root.glob('Review-*.md'))
    return sorted(f for f in visible if f.is_file() and not f.is_symlink())

def contested(d):
    pending={}
    for record in d['imports'].values():
        for sid,reason in record['conflicts']:
            if reason=='决定冲突':
                pending[sid]=reason
        for sid in record.get('accepted',[]):
            pending.pop(sid,None)
    return pending

def status(d,check=False):
    counts={s:0 for s in LABELS}
    problems=[]
    for s in d['shots'].values():
        counts[state(s['versions'][-1])]+=1
        if check:
            for v in s['versions']:
                f=media_path(v)
                if not f.is_file() or f.stat().st_size!=v['size'] or digest(f)!=v['sha']:
                    problems.append([s['id'],v['n'],'素材缺失或损坏'])
    if check:
        for v in film_files(d):
            f=media_path(v)
            if not f.is_file() or digest(f)!=v['sha']:problems.append([v['name'],'全片文件缺失或损坏'])
        for row in d.get('film',{}).get('cuts',[]):
            if row['version']!=d['shots'][row['id']]['versions'][-1]['n']:
                problems.append([row['id'],'全片仍是旧版本，请重新接入'])
    inbox=[]
    for f in reports():
        if f.is_symlink(): continue
        try:
            r,_=read_report(f)
            if r['project']!=d['project']:
                problems.append([f.name,'其他项目'])
            elif r['batch'] in d['imports'] and d['imports'][r['batch']]['sha']!=digest(f):
                problems.append([f.name,'已导入的批次内容变化'])
            elif r['batch'] not in d['imports']:
                inbox.append(f.relative_to(root).as_posix())
        except (ValueError,TypeError,KeyError,OSError):
            problems.append([f.name,'意见文件不可用'])
    if check:
        if not (root/'reviews').is_dir():problems.append(['reviews/','收件目录缺失'])
        for key,record in d['imports'].items():
            fail_if(not TOKEN.fullmatch(key),'批次 ID 异常')
            f=meta/'history'/(key+'.md')
            if not f.is_file() or f.is_symlink() or digest(f)!=record['sha']:
                problems.append([key,'历史文件缺失或变化'])
        page=root/'review.html'
        if not page.is_file() or js(d).replace('<',r'\u003c').replace('>',r'\u003e').replace('&',r'\u0026') not in page.read_text(encoding='utf8'):
            problems.append(['review.html','请运行 build 刷新'])
    out=dict(project=d['title'],round=d['round'],total=sum(counts.values()),reviewer=counts['pending']+counts['review'],
             tasks=counts['changes'],approved=counts['approved'],inbox=inbox[:8],inboxCount=len(inbox))
    dispute=contested(d)
    if dispute:
        out.update(conflictCount=len(dispute),conflicts=list(dispute)[:12])
        out['tasks']-=sum(state(d['shots'][sid]['versions'][-1])=='changes' for sid in dispute)
    if check or problems:
        out.update(issues=problems[:12],issueCount=len(problems))
    print(js(out))
    return 2 if problems else 0

def tasks(d,args):
    fail_if(args.offset<0 or not 1<=args.limit<=50,'分页范围无效')
    items=[]
    held=contested(d)
    for sid,s in d['shots'].items():
        if sid in held: continue
        v=s['versions'][-1]
        if state(v)!='changes' or (args.id and sid!=args.id): continue
        row=v['events'][-1]
        marks=row['marks']
        items.append(dict(id=sid,base=v['n'],file=v['path'],feedback=row['text'] if args.id else row['text'][:400],
                        marks=marks if args.id else [dict(ms=m['ms'],text=m['text'][:160]) for m in marks[:3]],
                        more=not args.id and (len(row['text'])>400 or len(marks)>3 or any(len(m['text'])>160 for m in marks))))
    end=args.offset+args.limit
    print(js(dict(total=len(items),items=items[args.offset:end],nextOffset=end if end<len(items) else None,conflicts=list(held)[:12])))

def main():
    global root,meta,current
    cli=argparse.ArgumentParser(description='FrameReview · 离线审阅')
    cli.add_argument('--project','-p',type=Path,default=Path.cwd(),help='项目根目录')
    sub=cli.add_subparsers(dest='command',required=True)
    sub.add_parser('init').add_argument('title')
    a=sub.add_parser('add')
    a.add_argument('files',nargs='+')
    a.add_argument('--id')
    a.add_argument('--chapter',default='')
    a.add_argument('--title')
    u=sub.add_parser('update')
    u.add_argument('id')
    u.add_argument('file')
    u.add_argument('--base',type=int,required=True)
    u.add_argument('--note',required=True)
    u.add_argument('--reopen',action='store_true')
    sub.add_parser('import').add_argument('report',type=Path,nargs='?')
    for name in ['check','status','build','open']:
        sub.add_parser(name)
    film=sub.add_parser('film',help='接入已有全片、镜头时间线和对齐音轨')
    film.add_argument('video')
    film.add_argument('timeline',type=Path)
    for opt in ('voice','music','effects','poster'):film.add_argument('--'+opt)
    t=sub.add_parser('tasks')
    t.add_argument('--id')
    t.add_argument('--limit',type=int,default=8)
    t.add_argument('--offset',type=int,default=0)
    args=cli.parse_args()
    root=args.project.expanduser().resolve()
    meta=root/'.review'
    current=meta/'current.json'
    cmd=args.command
    for f in [meta,meta/'history',root/'reviews',current,root/'media',root/'review.html']:
        fail_if(f.is_symlink(),'项目内部目录或入口不能使用符号链接')
    if cmd=='init':
        fail_if(any((root/k).exists() and not (root/k).is_dir() for k in ('media','reviews')),'媒体或收件目录被同名文件占用')
        fail_if((root/'review.html').exists() or meta.exists(),'目录已有审阅项目或同名文件')
        fail_if(not args.title.strip(),'请输入项目名称')
        meta.mkdir(parents=True)
        for path in [root/'media',meta/'history',root/'reviews']:
            path.mkdir(exist_ok=True)
        build(dict(schema=VERSION,project=uuid.uuid4().hex,title=args.title,round=1,shots={},imports={}))
        print('已建立项目。用 add 添加素材。')
        return
    if cmd in ['add','update','import','build','film']:
        fail_if(not current.is_file(),'请先 init 或检查 --project')
        lock=meta/'writing.lock'
        try:
            lock.mkdir()
        except FileExistsError:
            raise ValueError('项目正在写入。若上次异常退出，确认无人写入后移除空目录 .review/writing.lock')
        try:
            d=load()
            if cmd=='film':return attach_film(d,args)
            if cmd=='add': return add(d,args)
            if cmd=='update': return update(d,args)
            if cmd=='import':
                if args.report: return import_file(d,args.report)
                bad=False
                files=reports()
                if not files:print('未发现意见文件。将下载的 Markdown 放入 reviews/，或显式提供文件路径。')
                for report in files:
                    try:
                        packet,raw=read_report(report)
                        prev=d['imports'].get(packet['batch'])
                        if prev and prev['sha']==hashlib.sha256(raw).hexdigest():continue
                        result=import_file(d,report)
                        if result:bad=True
                    except (TypeError,ValueError,KeyError,AttributeError,RecursionError) as err:
                        print(report.name,str(err),file=sys.stderr)
                        bad=True
                return 2 if bad else 0
            build(d,False)
            print(root/'review.html')
        finally:
            lock.rmdir()
        return
    d=load()
    if cmd=='open':
        import webbrowser
        print(root/'review.html')
        webbrowser.open((root/'review.html').as_uri())
    elif cmd=='tasks':
        tasks(d,args)
    else:
        return status(d,cmd=='check')

if __name__=='__main__':
    try:
        sys.exit(main())
    except (ValueError,KeyError,TypeError,IndexError,OSError,AttributeError,RecursionError) as err:
        print('FrameReview · '+str(err),file=sys.stderr)
        sys.exit(2)
