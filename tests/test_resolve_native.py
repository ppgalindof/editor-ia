from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scr'))
from resolve_native import opacity


class FusionOpacityTests(unittest.TestCase):
    def test_late_card_overwrites_fusions_implicit_visible_frame_zero(self):
        class Merge:
            Name='MergeFixture'
            keys={0:1}
            def GetInput(self,key,frame):
                if frame in self.keys: return self.keys[frame]
                a=max(k for k in self.keys if k<frame)
                b=min(k for k in self.keys if k>frame)
                return self.keys[a]+(self.keys[b]-self.keys[a])*(frame-a)/(b-a)
        merge=Merge()
        def set_keys(comp,tool,key,values): tool.keys.update(dict(values))
        with patch('resolve_native.animate',side_effect=set_keys):
            opacity(None,merge,1470,1815,2172,10,14)
        self.assertEqual(merge.GetInput('Blend',128),0)
        self.assertEqual(merge.GetInput('Blend',1469),0)
        self.assertEqual(merge.GetInput('Blend',1500),1)
        self.assertEqual(merge.GetInput('Blend',1815),0)
