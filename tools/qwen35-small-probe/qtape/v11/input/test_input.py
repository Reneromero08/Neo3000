"""Mutation checks on private copies of the two sealed observations."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parent))
import verify as v
import study as s


class Protocol(unittest.TestCase):
    def test_chunks(self):
        raw="é🌌".encode()
        one,h=s.lex_frame(bytes(32),1,0,[raw])
        many,k=s.lex_frame(bytes(32),1,0,[bytes([x]) for x in raw])
        self.assertEqual(h,k)
        self.assertNotEqual(one,many)
        for chunks in ([b""],[b"a"*4097],[b"\xed\xa0\x80"],[b"\xe2\x82"]):
            self.assertRaises(ValueError,s.lex_frame,bytes(32),1,0,chunks)

    def test_column(self):
        good=s.u32(0,42,1024,6144)
        s.check_column(good,0,42)
        for bad in (good[:15],good+b"\0",s.u32(0,42,6144,1024),s.u32(1,42,1024,6144)):
            self.assertRaises(ValueError,s.check_column,bad,0,42)
        for i,n in ((0,0),(0,225),(1,2)):
            self.assertRaises(ValueError,s.check_column,s.u32(i,n,1024,6144),i,n)

    def test_receipt(self):
        x,y,owner=b"fresh",s.u32(1),s.digest(b"owner")
        fields=s.digest(x)+s.digest(b"changed")+owner+s.digest(y)
        raw=fields+s.digest(fields)
        s.projection_receipt(raw,x,y,owner,False)
        for args in ((raw,x,y,owner,True),(raw,b"stale",y,owner,False),(raw,x,y+b"x",owner,False),
                     (raw,x,y,bytes(32),False),(raw[:-1],x,y,owner,False)):
            self.assertRaises(ValueError,s.projection_receipt,*args)


class Evidence(unittest.TestCase):
    def setUp(self):
        self.lex=v.load("lexicon",s.LEX_PROOF)
        self.trial=v.load("qkv32",v.QKV_PROOF)

    def test_actual(self):
        self.assertEqual(v.lexical(self.lex)["ids"],8000)
        self.assertTrue(v.neural(self.trial,self.lex)["passed"])

    def test_lex(self):
        for field in ("on","native","off","changed","restored","request","roundtrip"):
            d=deepcopy(self.lex)
            row=d["result"]["lexical"]["records"][15]
            # Arbitrary alternative live witnesses are protected by the
            # whole-record pin. Here invalidate the actual ablation invariant.
            row[field]={"off":row["on"], "changed":"00"*32}.get(field,"ab"*32)
            self.assertRaises(ValueError,v.lexical,d)

    def test_bad_ablation(self):
        guest=self.trial["result"]["guest"]["records"][0]
        off=self.trial["result"]["ablate"]["records"][0]
        off["hidden"]=guest["hidden"]
        self.assertRaises(ValueError,v.neural,self.trial,self.lex)

    def test_loan(self):
        for field in ("root","pieces","weights","owner","returned"):
            d=deepcopy(self.trial)
            d["result"]["guest"][field]="ab"*32
            self.assertRaises(ValueError,v.neural,d,self.lex)

    def test_executed_projection(self):
        for field,value in (("cols",2),("receipt","00"*160),("output","ab"*32)):
            d=deepcopy(self.trial)
            d["result"]["guest"]["records"][1]["projection"][field]=value
            self.assertRaises(ValueError,v.neural,d,self.lex)

    def test_native_parity(self):
        for field,value in (("scores","ab"*32),("hidden","ab"*32),("piece","ff")):
            d=deepcopy(self.trial)
            d["result"]["native"]["records"][1][field]=value
            self.assertFalse(v.neural(d,self.lex)["passed"])
        self.trial["result"]["native"]["records"][1]["projection"]["output"]="ab"*32
        self.assertFalse(v.neural(self.trial,self.lex)["passed"])

    def test_sequence(self):
        for field,value in (("prior",0xffffffff),("step",7),("pos",0),("cut",0),
                            ("eog",True),("token",248320),("first",float("inf"))):
            d=deepcopy(self.trial)
            d["result"]["guest"]["records"][1][field]=value
            self.assertRaises(ValueError,v.neural,d,self.lex)

    def test_pressure(self):
        self.trial["guard"]["swap_peak_bytes"]=4096
        self.assertRaises(ValueError,v.neural,self.trial,self.lex)


if __name__=="__main__":
    unittest.main()
