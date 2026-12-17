"""Model handoff: the reference is used for dimensions, never as document art."""
import sys,json,hashlib
from collections import Counter
from pathlib import Path
from PIL import Image, ImageOps
sys.path.insert(0,str(Path(__file__).resolve().parent/'engine'))
import render

def main():
    job=Path(sys.argv[1]).resolve(strict=True);image=Path(sys.argv[2]).resolve(strict=True)
    render.need(image.stat().st_size<=20*1024**2,'Input too large')
    with Image.open(image) as im:
        render.need(im.format in ('JPEG','PNG','WEBP') and not getattr(im,'is_animated',False),'Static JPEG/PNG/WebP only')
        render.need(im.width*im.height<=40000000,'Too many pixels')
        size=ImageOps.exif_transpose(im).size
    inv=json.loads((job/'inventory.json').read_text(encoding='utf-8-sig'),object_pairs_hook=render.object_pairs)
    p=render.load(job);summary=render.validate(p)
    render.need(size==(p['w'],p['h']),'原图与画板尺寸不一致 '+str(size))
    render.need(set(inv['groups'])==set(p['required']),'必需组件清单改变')
    labels=Counter(i['text'] for s in p['sections'] for g in s['groups'] for i in g['items'] if i['t']=='text')
    expected=Counter(inv['labels']);render.need(labels==expected,'活字清单不匹配 缺:'+str(expected-labels)+' 多:'+str(labels-expected))
    if '--check' in sys.argv:return dict(ok=True,**summary)
    report=render.render(job,p,summary)
    render.need(report['ok'],str(report['issues']))
    for k in ['full','native','art']:
        with Image.open(job/('result_'+k+'.png')) as im:
            render.need(im.size==size,'预览尺寸不符');im.verify()
    return dict(ok=True,file=str(job/'result.ai'),sourceHash=hashlib.sha256(image.read_bytes()).hexdigest(),**summary)
if __name__=='__main__':
    try:print(json.dumps(main()))
    except Exception as e:print(json.dumps(dict(ok=False,reason=str(e))));sys.exit(1)
