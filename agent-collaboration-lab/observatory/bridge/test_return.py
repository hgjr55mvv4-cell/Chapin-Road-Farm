import unittest
from pathlib import Path
from ledger import read,unpack,answer,packet,task,digest
from return_check import check
class Returns(unittest.TestCase):
    def setUp(self):
        self.src=read(Path(__file__).with_name('pilot.obs'))
        self.tasks=unpack(self.src)
        self.r=[answer(t,'example') for t in self.tasks]
    def test_valid(self):
        self.assertEqual(check(self.src,packet(self.tasks+self.r))['identity'],'unverified')
    def test_no_reply(self):
        with self.assertRaises(ValueError):check(self.src,self.src)
    def test_incomplete(self):
        with self.assertRaises(ValueError):check(self.src,packet(self.tasks+self.r[1:]))
    def test_changed(self):
        with self.assertRaises(ValueError):
            check(self.src,packet(self.tasks+self.r+[task('extra','distinct',[0])]))
    def test_mixed_labels(self):
        self.r[0]['actor']='other'
        with self.assertRaises(ValueError):check(self.src,packet(self.tasks+self.r))
    def test_wrong(self):
        self.r[0]['value']+=1
        with self.assertRaises(ValueError):check(self.src,packet(self.tasks+self.r))
