import csv, io, json, zipfile, shutil, sys
from pathlib import PurePosixPath

def rows(z, name):
    with z.open(name) as raw, io.TextIOWrapper(raw, encoding='utf-8-sig', newline='') as f:
        reader=csv.DictReader(f)
        yield reader.fieldnames or []
        yield from reader

def consolidate(source, destination):
    context=['Rule Name','Rule ID','Evaluation ID','Cloud Provider','Target Account ID','Target Account Name','Target Regions','Execution Status','Created At']
    extra=['Evaluation: '+x for x in context]+['Source File']
    with zipfile.ZipFile(source) as z, zipfile.ZipFile(destination,'w',zipfile.ZIP_DEFLATED,allowZip64=True) as out:
        meta=rows(z,'metadata.csv'); next(meta); lookup={r['Evaluation ID']:r for r in meta}
        summary={'evaluations':len(lookup),'files':{}}
        for original,new in [('metadata.csv','all_evaluations.csv'),('export-manifest.json','export-manifest.json')]:
            if original in z.namelist():
                with z.open(original) as a,out.open(new,'w',force_zip64=True) as b: shutil.copyfileobj(a,b)
        for kind,target in [('resources.csv','all_resources.csv'),('actioned-resources.csv','all_actioned_resources.csv')]:
            names=[n for n in z.namelist() if PurePosixPath(n).name==kind and '/' in n]
            fields=[]; empty=0; count=0; missing=0
            for n in names:
                it=rows(z,n); header=next(it); it.close()
                for h in header:
                    if h not in fields: fields.append(h)
            prefix=''
            while any(prefix+h in fields for h in extra): prefix+='_' 
            with out.open(target,'w',force_zip64=True) as raw,io.TextIOWrapper(raw,encoding='utf-8-sig',newline='') as f:
                writer=csv.DictWriter(f,fieldnames=[prefix+h for h in extra]+fields); writer.writeheader()
                for n in names:
                    folder=n.split('/')[0]; eid=next((e for e in lookup if folder.endswith('_'+e)),None)
                    m=lookup.get(eid,{})
                    if not m: missing+=1
                    it=rows(z,n); next(it); before=count
                    for r in it:
                        if None in r: raise ValueError('Malformed CSV row in '+n)
                        r.update({prefix+'Evaluation: '+k:m.get(k,'') for k in context}); r[prefix+'Source File']=n; writer.writerow(r); count+=1
                    if count==before: empty+=1
            summary['files'][target]={'source_files':len(names),'empty_files':empty,'rows':count,'unmatched_metadata_files':missing}
        out.writestr('consolidation-summary.json',json.dumps(summary,indent=2))
    return summary

if __name__=='__main__':
    print(consolidate(sys.argv[1],sys.argv[2]))
