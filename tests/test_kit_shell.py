"""Shell adaptation tests for the kit backend. No local desktop required."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import config_sync as cs


class KitShell(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)/'account'
        self.repo = Path(temp.name)/'repo'
        self.ctx = cs.Context(self.home,self.home/'state',self.repo)
        self.live = self.ctx.config_omarchy/'shell.json'
        self.remote = self.repo/cs.SHELL_REL
        self.item = dict(path=cs.SHELL_REL,local_path=str(self.live),repo_path=str(self.remote))
        self.presets = self.home/'.local/state/omarchy-setup-kit/bar-presets.json'
        standard = dict(id='micro.freebar',layout=dict(center=[dict(id='tmn73.calendar')]),background='none')
        notch = dict(id='micro.freebar',layout=dict(right=[dict(id='tmn73.calendar')]),
                     background='opaque',freeTrayOrder=['meter'],freeInvertColors=False)
        cs.write_json(self.presets,dict(standard=standard,notch=notch))
        cs.write_json(self.remote,dict(bar=standard,plugins=[dict(id='demo')],idle=dict(lock=30)))
        notch['freePositionsNotch'] = {'camera':0.33}
        notch['layout']['right'][0]['hiddenCalendars']=['personal']
        cs.write_json(self.live,dict(bar=notch,plugins=[dict(id='demo',avatar='local.png')],idle=dict(lock=30)))

    def equal(self):
        return (cs.file_hash(self.live,cs.SHELL_REL,within=self.home)
                == cs.file_hash(self.remote,cs.SHELL_REL,within=self.repo))

    def test_canonical_hash_and_kit_opt_in(self):
        self.assertTrue(self.equal())
        self.presets.unlink()
        self.assertFalse(self.equal())

    def test_apply_retains_profile_and_account_fields(self):
        data=cs.load_json(self.remote)
        data['idle']['lock']=90
        cs.write_json(self.remote,data)
        self.assertFalse(self.equal())
        prev=cs.load_json(self.live)
        cs.copy_mapped_file(self.item,'apply',src_root=self.repo,dst_root=self.home)
        prev['idle']['lock']=90
        self.assertEqual(cs.load_json(self.live),prev)
        self.assertTrue(self.equal())

    def test_publish_only_transfers_shared_edits(self):
        data=cs.load_json(self.live)
        data['dock']={'position':'left'}
        cs.write_json(self.live,data)
        self.assertFalse(self.equal())
        expected=cs.load_json(self.remote)
        expected['dock']=data['dock']
        cs.copy_mapped_file(self.item,'publish',src_root=self.home,dst_root=self.repo)
        self.assertEqual(cs.load_json(self.remote),expected)
        self.assertTrue(self.equal())

    def test_custom_layout_and_new_repo_widgets_remain_visible(self):
        original=cs.load_json(self.live)
        local=cs.load_json(self.live)
        local['bar']['layout']['right'].append({'id':'new.widget'})
        cs.write_json(self.live,local)
        self.assertFalse(self.equal())
        cs.write_json(self.live,original)
        remote=cs.load_json(self.remote)
        remote['bar']['layout']['left']=[{'id':'shared.widget'}]
        cs.write_json(self.remote,remote)
        self.assertFalse(self.equal())
        cs.copy_mapped_file(self.item,'apply',src_root=self.repo,dst_root=self.home)
        self.assertEqual(cs.load_json(self.live)['bar']['layout']['left'],[{'id':'shared.widget'}])
        self.assertTrue(self.equal())

    def test_three_way_merge_keeps_machine_fields_local(self):
        base=self.remote.read_bytes()
        out=cs.load_json(self.remote)
        out['idle']['lock']=90
        cs.write_json(self.remote,out)
        current=cs.load_json(self.live)
        current['extra']='shared'
        cs.write_json(self.live,current)
        merged,conflicts=cs.merge_versions(self.ctx,cs.SHELL_REL,base,self.live.read_bytes(),self.remote.read_bytes())
        self.assertFalse(conflicts)
        out['extra']='shared'
        self.assertEqual(json.loads(merged),out)
        with patch.object(cs,'plan_merge',return_value={'merged':merged}):
            cs.write_merged_files(self.ctx,self.repo,[self.item],{},'apply')
        current['idle']['lock']=90
        self.assertEqual(cs.load_json(self.live),current)


if __name__=='__main__':
    unittest.main()
