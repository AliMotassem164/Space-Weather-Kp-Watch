import time,flow,delivery
from api import api
flow.open_group()
start=delivery.offset()
print('Beginning offset',start,flush=True)
assert api('processors/'+flow.ids['08'])['component']['config']['properties']['active']=='${kp_index:toNumber():ge(4)}'
try:
    flow.threshold(0)
    flow.audit('test-threshold')
    for _ in range(40):
        time.sleep(6)
        if delivery.offset()>start:
            delivery.verify(start)
            flow.audit('published')
            break
    else: raise RuntimeError('No live messages before timeout')
finally:
    flow.threshold(4)
    flow.audit('restored')
    assert api('processors/'+flow.ids['08'])['component']['config']['properties']['active']=='${kp_index:toNumber():ge(4)}'
