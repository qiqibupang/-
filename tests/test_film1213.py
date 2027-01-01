import json, sys, os, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
ROOT = Path(os.environ.get('ZSQ_ROOT',Path(__file__).resolve().parents[1]/'zsq'))
sys.path.insert(0,str(ROOT/'scripts'))
import workflow as gate, fight_library as lib, film_rules as film

REQ = '两人拉开距离，分别蓄力释放大招，双方招式成型后远程对轰'
GOOD = """两人蹬碎石板，借反力拉开距离，各退到战场两端，尘土飞扬。
甲起手结印，烈焰蓄力，全景火龙完整成型。
切到乙抬手，寒气汇聚，远景冰龙成型。
两条龙在开阔中场相撞，全景能看清两侧，碎石震飞。"""


class Film1213(unittest.TestCase):
    def test_coverage(self):
        db=lib.bundled_data()
        entries=[x for x in db['rows'] if x.get('file')]
        self.assertEqual(len({r["id"] for r in db["rows"]}),len(db["rows"]))
        self.assertEqual({r["id"] for r in entries if r["group"]=="rule"}, {"rule-"+n for n in film.RULES})
        self.assertEqual(sum(r["title"].startswith("模块") for r in entries),17)
        for path in lib.source_files(lib.BUNDLE/'film'):
            gathered=[r for r in entries if r["file"]=='film/'+path.name]
            original=path.read_text(encoding="utf-8-sig").splitlines()
            self.assertEqual([i for r in gathered for i in range(r['line'],r['end']+1)],list(range(1,len(original)+1)))
            for r in gathered:
                self.assertEqual(r["text"],'\n'.join(original[r['line']-1:r['end']]).strip())
        for i in [0,'0.5',7,28,37,40,46]:
            row=lib.rank(entries,"铁律"+str(i),"rule",1)[0]
            self.assertEqual(row["id"],"rule-"+str(i))

    def test_routing(self):
        for cue in [REQ,'一人开大，另一人也开大','一方先放大招，另一方再放大招','双方先拔剑后退，分别开大','双方施法对轰','两个人同时开大，远程对波','两位法师隔空斗法','双人合击','敌我各自施法，火龙冰龙在中场相撞','甲和乙同时开大','双人大招对轰','双人各放一招必杀']:
            with self.subTest(cue=cue):
                plan=gate.plan(dict(request=cue,stage='prompt',files=['prompt.txt']))
                self.assertEqual(plan['casting']['rules'],[37,40])
                entries={r['id']:r for r in plan['creative']['items']}
                self.assertEqual(plan["director"]["mode"],"duel_cast")
                for code,term in [('rule-37','翻车对照表'),('rule-40','大招不吃贴脸饭')]:
                    self.assertIn(code,plan['checks'])
                    self.assertIn(term,entries[code]['excerpt'])
                    self.assertEqual(len(entries[code]['excerpt']),entries[code]['chars'])
        for cue in ['甲单人开大','两个人合力发一个大招','两人交手，甲放大招，乙闪避','一人开大，另一人格挡']:
            self.assertEqual(film.scope(cue),'single')
        for cue in ['两人互砍','两人贴身快打，不放大招','两门火炮远程对轰','展开大旗','只换人，保留原动作，两人放大招','纯文戏']:
            self.assertFalse(film.scope(cue),cue)

    def test_stop_and_negation(self):
        self.assertTrue(film.constraints("两人各自开大，最后不碰撞",[],"prompt")["no_contact"])
        self.assertFalse(film.scope("别开大，改成刀剑互砍"))
        self.assertFalse(film.scope("两人举剑对撞"))
        cast=film.constraints("双人大招对波，停在蓄力阶段",[],"prompt")
        self.assertFalse(film.inspect_cast(cast,"双方蹬碎石板，借反力拉开距离。甲结印蓄力。"))
        self.assertTrue(film.inspect_cast(cast,GOOD))

    def test_order_and_distance(self):
        spec=film.constraints(REQ,[],'prompt')
        self.assertFalse(film.inspect_cast(spec,GOOD))
        for before,after,key in [
         (GOOD.splitlines()[0],"两人贴脸起手。","40"),
         ('甲起手','双方同框同时蓄力，甲起手','37'),
         ('切到乙抬手','切到甲抬手','37'),
         ('切到乙抬手','两招对撞，切到乙抬手','37'),
         ('远景冰龙成型','远景冰龙还没成型就被打断','37'),
         ('切到乙抬手，寒气汇聚，远景冰龙成型。','','37'),
         ('甲起手结印','甲起手乙结印','37'),
         ('全景能看清两侧','全景能看清两侧，特写持续1.5秒','37'),
         ('开阔中场相撞','战场尽头相撞','40'),
         ('在开阔中场相撞','彼此分开','37')]:
            bad=GOOD.replace(before,after)+'\n【负面提示词】'+GOOD
            self.assertIn("铁律"+key, str(film.inspect_cast(spec,bad)),before)
        self.assertFalse(film.inspect_cast(film.constraints("甲单人开大",[],"prompt"),'\n'.join(GOOD.splitlines()[:2])))

    def test_actual_prose_and_send(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            for req in [REQ,"再生成一版"]:
                b=dict(request=req,files=["prompt.txt"],stage='generate')
                path=d/"prompt.txt"
                path.write_text(GOOD,encoding="utf8")
                payload=dict(prompt=GOOD)
                receipt=gate.preflight(b,d,payload)
                self.assertIn("rules_sha256",receipt)
                bad=GOOD.replace('甲起手','两人同框同时蓄力，甲起手')
                path.write_text(bad,encoding="utf8")
                with self.assertRaisesRegex(ValueError,'铁律37'):
                    gate.preflight(b,d,dict(prompt=bad))
                with self.assertRaisesRegex(ValueError,'不一致'):
                    gate.preflight(b,d,payload)

    def test_snapshot_and_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            b=dict(request="双人大招对轰",stage='script',files=['稿.md'])
            path=d/'稿.md'
            path.write_text(GOOD,encoding='utf8')
            p=gate.plan(b)
            rec=gate.snapshot(b,p,d)
            for i,(k,r) in enumerate(rec['checks'].items()):
                r.update(status='pass',file='稿.md',quote='各退到战场两端' if k!='rule-37' else '远景冰龙成型',result='按场地与两段施法核对 '+k)
            dr=rec['direction']
            dr["moments"]=dict(first='甲起手结印',second='切到乙抬手',contact='中场相撞',result='碎石震飞')
            dr['uses']=[dict(id=r['id'],quote='中场相撞',reason='确认两边成型后碰撞 '+r['id']) for r in p['creative']['items']]
            self.assertEqual(gate.verify(b,rec,d),[])
            del rec['checks']['rule-40']
            self.assertIn('rule-40',str(gate.verify(b,rec,d)))
            path.write_text(GOOD.replace('远景冰龙成型','冰龙被截断'), encoding='utf8')
            rec['sha256']['稿.md']=gate.file_hash(path)
            self.assertIn('铁律37',str(gate.verify(b,rec,d)))
