"""Restore omitted historical inputs. Philippines transcription recovery is explicitly circular."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import pypdfium2

HERE=Path(__file__).resolve().parent
REPO=HERE.parents[1]
R9='453c1854c4780f0c3fab389729e21a9f769b5f99'


def write(path, data):
    path.write_text(json.dumps(data,indent=2,ensure_ascii=False)+'\n')


def restore(root):
    pkg=root/'data/raw/australia_recent_v6'
    def release(year):
        return subprocess.check_output(['git','-C',str(REPO),'show',f'{R9}:site/app/data/chunks/AUS-{year}.json.gz'])
    prior=json.loads(gzip.decompress(release(2025)))
    obs=json.loads((root/'data/research/asia_pacific/observations.json').read_bytes())
    obs=[r for r in obs if r['destination']=='Australia' and r['year']==2025 and
         (r['metric']=='visa_application_charge_revenue' or r.get('nationality')=='WORLD' and r.get('visa_type')=='600' and r.get('year_type')=='financial')]
    assert sum(r['amount'] for r in prior)==4154314000
    write(pkg/'baseline_inputs.json',dict(commit=R9,selected_prior_flows=prior,selected_prior_observations=obs,unchanged_baselines={'aus_2024_flows_sha256':hashlib.sha256(release(2024)).hexdigest()},hash_basis='original compressed R9 chunk bytes'))
    pkg=root/'data/raw/south_asia_expansion_v7'
    f=pkg/'npl_fcgo_cfs2025.pdf'
    pdf=pypdfium2.PdfDocument(f)
    doc={'original_sha256':hashlib.sha256(f.read_bytes()).hexdigest(),'capture_method':'manual_visual_transcription_from_archived_original'}
    for key,n in [('collection',180),('utilization',184)]:
        target=root/'docs/validation'/f'nepal-p{n}.png'
        pdf[n-1].render(scale=1.8).to_pil().save(target)
        doc[key]=dict(pdf_page=n,rendered_page=str(target.relative_to(root)),amount_npr='4725958738.12',raw_amount='4,725,958,738.12')
    write(pkg/'npl_cfs2025_visual_transcription.json',doc)
    # Restore this transcription-only package from archived release rows with original PDF hashes.
    # These rows do not qualify as an independent source-to-output verification.
    d=json.load(gzip.open(REPO/'site/app/data/full-data.json.gz'))
    records=[r for r in d['observations'] if (r.get('observation_id') or '').startswith('ph7_')]
    src=[dict(**{k:s[k] for k in ('source_id','title','url','sha256')},filename=Path(s['local_path']).name,evidence_use=s.get('evidence_use','published context')) for s in d['sources'] if s.get('package')=='philippines_expansion_v7']
    grouped=dict(passport_and_visa_fees={},non_board_action={},immigration_registration={})
    for label,pre in [('passport_and_visa_fees','ph7_passport_visa_collections_'),('non_board_action','ph7_non_board_within_six_days_'),('immigration_registration','ph7_immigration_registration_')]:
        for r in records:
            if not r['observation_id'].startswith(pre):continue
            year,period=r['observation_id'][len(pre):].split('_')
            g=grouped[label].setdefault(year,{})
            if label=='non_board_action':
                value=list(map(int,r['original_value'].split('/')))
                g['explicit_visas_label']=r['original_unit']=='visas'
                detail,total='quarter_pairs','annual_pair'
            else:
                value=str(r['original_value']).replace(',','') if label=='passport_and_visa_fees' else r['value']
                detail,total='quarters','total'
            if period.startswith('q'):g.setdefault(detail,{})[int(period[1:])]=value
            else:g[total]=value
        for g in grouped[label].values():
            field='quarter_pairs' if label=='non_board_action' else 'quarters'
            g[field]=[v for _,v in sorted(g[field].items())]
    write(root/'data/raw/philippines_expansion_v7/inputs.json',dict(sources=src,**grouped,provenance='Recovered prior transcription from R12 release. Not independent evidence.'))

if __name__=='__main__':
    import sys
    restore(Path(sys.argv[1]).resolve())
