import unittest
from abm.cartography import Projection, EXTENTS, clip_segment, clip_polygon, load_layers
from abm.catalog import read_catalog
from abm.geography import load_network

class GeographyAndCatalogTests(unittest.TestCase):
    def test_projection_places_north_up_and_roundtrips_reference(self):
        projection=Projection(EXTENTS["regional"][0],850,370)
        map_point=(70.7933333333,36.21)
        self.assertTrue(projection.contains(map_point))
        self.assertFalse(Projection(EXTENTS["local"][0],850,370).contains(map_point))
        pixel=projection.point(map_point)
        for a,b in zip(map_point,projection.inverse(*pixel)):
            self.assertAlmostEqual(a,b,places=10)
        self.assertLess(projection.point((map_point[0],40))[1],pixel[1])
        self.assertEqual(clip_segment((0,0),(4,4),(1,2,3,5)),((2.,2.),(3.,3.)))
        self.assertIsNone(clip_segment((0,0),(1,1),(2,2,3,4)))
        self.assertEqual(set(clip_polygon([(-5,-5),(5,-5),(5,5),(-5,5)],(-1,-1,1,1))),
                         {(-1,-1),(1,-1),(1,1),(-1,1)})

    def test_layers_and_reference_coordinate_match(self):
        layers=load_layers()
        by_layer=lambda k:{f["properties"]["name"]:f for f in layers[k]}
        for label in ("天山","塔克拉玛干沙漠","塔里木河"):
            self.assertIn(label,by_layer("regional"))
        for label in ("克孜尔石窟","库木吐喇石窟","苏巴什佛寺"):
            self.assertIn(label,by_layer("local"))
        self.assertFalse(any("geodoi.ac.cn" in f["properties"]["source"] for features in layers.values() for f in features))
        catalog=read_catalog()
        sar=catalog["locations"]["sar"]
        old=by_layer("regional")[sar["map_feature"]]["geometry"]["coordinates"]
        self.assertAlmostEqual(sar["coord"][0],old[0],places=5)
        self.assertEqual(sar["coord"][1],old[1])
        self.assertNotIn("map_feature",catalog["locations"]["pamir"])
        geo,_=load_network()
        self.assertEqual(geo.nodes["kizil"].coordinates,tuple(by_layer("local")["克孜尔石窟"]["geometry"]["coordinates"]))

    def test_degradation_phases_not_linked_to_mines(self):
        rows={m["id"]:m for m in read_catalog()["materials"]}
        self.assertGreaterEqual(len(rows),18)
        self.assertIn("未完成逐样本唯一归源",rows["lapis"]["provenance"])
        for name in ("lavendulan","lead_dioxide"):
            self.assertIn("变色",rows[name]["role"])
            self.assertFalse(rows[name]["locations"])
