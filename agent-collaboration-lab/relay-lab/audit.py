"""Additional post-trial probes, including a newer correction after acceptance."""
from pathlib import Path
import json
import tempfile
from contest import worker,encode,check,reject
from relay import accept,deliver,issue,connect,status,request,sha


def run():
    with tempfile.TemporaryDirectory() as tmp:
        directory=Path(tmp)
        task=directory/'current.json'
        sink=directory/'snapshot'
        db=connect(directory/'lab.db')
        try:
            first=encode(dict(id='replacement',version=1,rows=[['A',1,40]]))
            task.write_bytes(first)
            original=worker(task)
            issue(db,first)
            check(accept(db,original)=='ACCEPTED')
            deliver(db,sink)
            second=encode(dict(id='replacement',version=2,rows=[['A',2,50],['A',2,52]]))
            h=issue(db,second)
            reject(lambda:accept(db,original))
            check(status(db)==[('replacement',2,h,'NO_RECEIPT')])
            task.write_bytes(second)
            review=worker(task)
            check(review.endswith('REVIEW -'))
            check(accept(db,review)=='ACCEPTED')
            deliver(db,sink)
            check(len(list(sink.glob('*.txt')))==2)
            check(status(db)==[('replacement',2,h,review)])
            check((sink/(h+'.txt')).read_text()=='CHECKED '+review)
            reject(lambda:issue(db,second.replace(b'52',b'50')))
            reject(lambda:request(first+b' '))
            reject(lambda:request(first.replace(b'40',b'true')))
            reject(lambda:request(first.replace(b'40',b'-1')))
            reject(lambda:accept(db,review+' extra'))
            reject(lambda:accept(db,review.replace('replacement','different')))
            print('PASS: replacement, authoritative head, old-reply rejection and invalid data')
        finally:
            db.close()


if __name__=='__main__':
    run()
