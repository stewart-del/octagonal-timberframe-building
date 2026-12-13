# TIMESTAMP START 2026-11-10T13:28:50+00:00 | REVISION R000001
import copy
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from build_runtime import split_optional_layers

class OptionalLayers(unittest.TestCase):
 def test_lossless_partition_with_separate_prototypes(self):
  mesh={'vertices':[[0,0,0],[1,0,0],[0,1,0]],'triangles':[[0,1,2]]}
  data={'parts':[{'id':'floor',**mesh},{'id':'nail','is_fastener':True,'center':[1,2,3],'mesh_instance':{'prototype':'nail','transform':[[1,0,0,1],[0,1,0,2],[0,0,1,3]]}}],'prototypes':{'nail':mesh},'architecture':{'parts':[{'id':'roof','displayRole':'roofCover',**mesh}], 'prototypes':{}}}
  before=copy.deepcopy(data);initial,bundles=split_optional_layers(data)
  self.assertEqual(data,before)
  self.assertEqual(initial['prototypes'],{})
  self.assertNotIn('mesh_instance',initial['parts'][1])
  self.assertNotIn('vertices',initial['architecture']['parts'][0])
  self.assertEqual(initial['parts'][1]['center'],[1,2,3])
  for original,stub in [(data['parts'][1],initial['parts'][1]),(data['architecture']['parts'][0],initial['architecture']['parts'][0])]:
   rebuilt={**stub,**bundles[stub['deferredLayer']]['parts'][stub['id']]};del rebuilt['deferredLayer']
   self.assertEqual(rebuilt,original)
  self.assertEqual(bundles['fasteners']['prototypes']['nail'],mesh)
 def test_fasteners_on_roof_belong_only_to_fastener_layer(self):
  initial,bundles=split_optional_layers({'parts':[{'id':'n','is_fastener':True,'displayRole':'roofCover'}]})
  self.assertEqual(set(bundles['fasteners']['parts']),{'n'});self.assertEqual(bundles['roofing']['parts'],{})
# TIMESTAMP START 2026-11-10T13:55:48+00:00 | REVISION R000004
class RoofStructureTests(unittest.TestCase):
 def test_structural_roof_is_not_deferred(self):
  data={'parts':[{'id':'rafter','displayRole':'roofStructure','schematicKind':'roofCover','vertices':[[1,2,3]]}]}
  initial,bundles=split_optional_layers(data)
  self.assertEqual(initial['parts'],data['parts'])
  assert not bundles['roofing']['parts']
# TIMESTAMP END 2026-11-10T13:55:48+00:00 | REVISION R000004

if __name__=='__main__':unittest.main()
# TIMESTAMP END 2026-11-10T13:28:50+00:00 | REVISION R000001
