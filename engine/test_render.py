"""Offline regression tests; never dispatch Illustrator."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import render

PLAN = dict(w=200, h=100, source='测试.png', background='#FFFFFF', required=['标题','山'], notes=[],
            sections=[dict(name='界面',groups=[dict(name='标题',items=[
                dict(t='text', x=100, y=30, size=16, text='标题', align='center',targetWidth=40)])]),
                      dict(name='插画',art=True,groups=[dict(name='山', items=[
                          dict(t='path', points=[[10,80],[80,60,60,50,90,65]],stroke='#002233')])])])
TSV = '''DOC\t3\t3\t2\t1\t0\t0\t200\t100
GROUP\t00  画布\t纸色\t1\t0\t0
GROUP\t界面\t标题\t0\t1\t0
GROUP\t插画\t山\t1\t0\t0
BOX\t纸色\tPathItem\t0\t0\t200\t100
BOX\t标题\tTextFrame\t80\t16\t120\t34
BOX\t山\tPathItem\t9\t49\t91\t81
TEXT\t标题\t标题\t80\t30\t40\tMicrosoftYaHei
EDIT_OK 纸色 标题'''


def fake_invoke(p, base):
    for name in render.OUTPUTS[:-1]:
        (base.parent/name).write_text(TSV if name.endswith('.tsv') else 'stub', encoding='utf8')


class Offline(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.job = Path(folder.name)
        self.path = self.job/'plan.json'
        self.path.write_text(json.dumps(PLAN),encoding='utf8')

    def test_preflight(self):
        args = [sys.executable,'-B',render.__file__,str(self.job),'--check']
        run = subprocess.run(args, capture_output=True, check=True)
        self.assertEqual(json.loads(run.stdout)['artLayers'],['插画'])
        self.assertEqual(list(self.job.iterdir()),[self.path])
        for data in ['{"w":1,"w":2}', '{"w":NaN}', 'alert(1)', json.dumps(PLAN)+';alert(1)']:
            self.path.write_text(data,encoding='utf8')
            with self.assertRaises(ValueError):
                render.load(self.job)
        self.assertEqual(subprocess.run(args, capture_output=True).returncode,1)

    def test_whitelist(self):
        for key in ['notes','required']:
            p = PLAN.copy()
            del p[key]
            with self.assertRaises(ValueError):
                render.validate(p)
        for index, changes in [
            (0,dict(script='alert(1)')), (0,dict(required=['不存在'])), (0,dict(notes=[1])),
            (0,dict(source='x\n#include foo')), (0,dict(w=True)), (0,dict(required=[])),
            (1,dict(art=True)), (2,dict(asset='ref.jpg')), (3,dict(t='image')),
            (3,dict(text='x\ny')), (3,dict(targetWidth=201)), (3,dict(bold=1)),
            (3,dict(x=300)), (3,dict(align='justify')), (3,dict(size=float('inf'))),
            (4,dict(points=[[0,1],[2,3]])), (4,dict(points=[[3,4],[1,2,3]])),
            (4,dict(points=[[2,2],[1,2,3,4,5,101]])), (4,dict(closed='yes')),
            (4,dict(asset='evil')), (4,dict(stroke='red')), (4,dict(opacity=0)),
            (4,dict(gradient=['#112233'])), (4,dict(points=[[1,2],[3,4,5,6,7,False]]))]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                p = copy.deepcopy(PLAN)
                s, a = p['sections']
                g = s['groups'][0]
                [p,s,g,g['items'][0],a['groups'][0]['items'][0]][index].update(changes)
                render.validate(p)
        p = copy.deepcopy(PLAN)
        items = p['sections'][0]['groups'][0]['items']
        items.append(dict(items[0],x=101))
        with self.assertRaisesRegex(ValueError,'重复活字'):
            render.validate(p)

    def test_shapes_and_quoting(self):
        p = copy.deepcopy(PLAN)
        p['source'] = '");throw Error(1);//'
        p['sections'].pop()
        p['required'] = ['标题']
        items = p['sections'][0]['groups'][0]['items']
        items.append(dict(t='rect',x=2,y=2,w=25,h=25,r=3,gradient=['#000000','#FFFFFF']))
        items.append(dict(t='ellipse',x=20,y=20,w=50,h=30,stroke='#8899aa'))
        self.assertEqual(render.validate(p)['artLayers'],[])
        script = render.script_for(p,self.job/'result')
        payload = script.rsplit('\n(',1)[1][:-1]
        self.assertEqual(json.loads(payload)['source'],p['source'])
        items[-1]['x'] = 150
        with self.assertRaises(ValueError):
            render.validate(p)

    def test_audit(self):
        base = self.job/'result'
        fake_invoke(PLAN,base)
        self.assertEqual(render.check(PLAN,base)['issues'],[])
        for old,new in [('120','210'), ('GROUP\t插画','GROUP\t错层'), ('\t80\t30','\t10\t30'),
                        ('EDIT_OK','FAIL'), ('DOC\t3','DOC\t4'), ('TEXT\t标题\t标题','TEXT\t标题\t错')]:
            base.with_suffix('.tsv').write_text(TSV.replace(old,new),encoding='utf8')
            self.assertTrue(render.check(PLAN,base)['issues'])

    @patch.object(render,'invoke',side_effect=fake_invoke)
    def test_publish(self, mock):
        summary = render.validate(PLAN)
        self.assertTrue(render.render(self.job, PLAN, summary)['ok'])
        self.assertEqual({p.name for p in self.job.iterdir()},set(render.OUTPUTS)|{'plan.json'})
        with self.assertRaisesRegex(ValueError,'overwrite'):
            render.render(self.job, PLAN, summary)
        mock.assert_called_once()


if __name__=='__main__':
    unittest.main()
