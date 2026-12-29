from flow import open_group,api,save
import flow,time
open_group()
for key in ('01','10','02'):
    request=dict(searchTerms={'ProcessorID':dict(value=flow.ids[key],inverse=False)},maxResults=150)
    q=api('provenance',dict(provenance=dict(request=request)),'POST')['provenance']
    for _ in range(40):
        time.sleep(.5)
        q=api('provenance/'+q['id'])['provenance']
        if q['finished']:break
    events=q['results']['provenanceEvents']
    rows=[{k:e.get(k) for k in ['eventId','eventTime','eventType','componentId','componentName','flowFileUuid','fileSize','transitUri','details']} for e in events if e['componentId']==flow.ids[key] and e['eventTime'].startswith(time.strftime('%m/%d/%Y',time.gmtime()))]
    print(key,len(rows),rows[:1])
    if rows:save('results/logs/provenance-'+key+'.json',rows)
    api('provenance/'+q['id'],method='DELETE')



